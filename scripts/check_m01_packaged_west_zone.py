"""Compare the saved West600 and original Varied packages in matched native QA runs."""

import argparse
from pathlib import Path
import re
import subprocess

import numpy as np

import check_m01_packaged_central_shore as shoreline
import check_m01_packaged_varied_swash as prior
from analyze_m01_west_near_water import CONTACT_EDGE_REGION, REGION, SHALLOWS_REGION
from check_m01_packaged_pale_carbonate_sand import BINARY, common_walk_window, moving_walk, pak_hashes, renderer_dimensions
from check_m01_west_near_water_trial import VIEWS
from stage_m01_fine_sand_exposure import GAME
from stage_m01_west_zone import NAME, OUTPUT, ROOT, SOURCE, TARGET, digest, guard, hashes, read_json, route, write_json


PACKAGES={'baseline':prior.CANDIDATE,'candidate':ROOT/f'.local/package-{NAME}/Windows'}
COOKED=Path('Saved/Cooked/Windows/Sanctuary')
SOURCE_VIEW={'west':'west','contact':'new-edge-contact','shallows':'western-shallows','limit':'western-limit'}
POSES={f'{name}-{scene}':(scene,*VIEWS[key]) for name,key in SOURCE_VIEW.items() for scene in ('day','morning')}
REGIONS={'west':REGION,'contact':CONTACT_EDGE_REGION,'shallows':SHALLOWS_REGION,'limit':SHALLOWS_REGION}
COOKED_ASSETS={prior.PROTECTED_COOKED:prior.DAMP_AND_GUIDE,
    Path(prior.DESTINATION):tuple(f'{name}_{prior.TAG}' for name in prior.MATERIAL_NAMES)}


def prepare():
    manifest=guard()
    prior.require_identity()
    reopened=read_json(OUTPUT/'reopen.json')
    if hashes(TARGET)!=reopened['maps'] or any(digest(path/BINARY)!=manifest['binary'] for path in PACKAGES.values()):
        raise RuntimeError('Both package executables and the reopened candidate maps must match their receipts')
    same={}
    for folder,names in COOKED_ASSETS.items():
        for asset in names:
            before={p.name:digest(p) for p in (SOURCE/COOKED/folder).glob(asset+'.*') if p.is_file()}
            after={p.name:digest(p) for p in (TARGET/COOKED/folder).glob(asset+'.*') if p.is_file()}
            if not before or before!=after:
                raise RuntimeError(f'The existing cooked water, sand or guide asset changed: {asset}')
            same.update((f'{folder.as_posix()}/{name}',sha) for name,sha in before.items())
    cooked_maps={}
    for scene,path in route.MAPS.items():
        cooked={mode:{p.name:digest(p) for p in (project/COOKED/path.parent).glob(path.stem+'.*') if p.is_file()}
            for mode,project in zip(PACKAGES,(SOURCE,TARGET))}
        if not cooked['baseline'] or cooked['baseline']==cooked['candidate']:
            raise RuntimeError(f'The changed {scene} map did not reach the local cook')
        cooked_maps[scene]=cooked
    packages={mode:pak_hashes(package) for mode,package in PACKAGES.items()}
    old=read_json(prior.OUTPUT/'package-identity.json')
    if packages['baseline']!=old['candidate'] or packages['baseline']==packages['candidate']:
        raise RuntimeError('The existing Varied archive and newly cooked West600 archive are required')
    write_json(OUTPUT/'package-identity.json',dict(binary=manifest['binary'],archives=packages,saved_maps=reopened['maps'],
        cooked_maps=cooked_maps,unchanged_cooked=same,credits=digest(shoreline.native.CREDITS)))


def require_identity():
    manifest=read_json(OUTPUT/'package-identity.json')
    if hashes(TARGET)!=manifest['saved_maps'] or digest(TARGET/GAME)!=manifest['binary']:
        raise RuntimeError('The saved West600 maps or native game target changed')
    for mode,package in PACKAGES.items():
        executable=package/BINARY
        if (digest(executable)!=manifest['binary'] or pak_hashes(package)!=manifest['archives'][mode]
                or digest(executable.parent/'CREDITS.md')!=manifest['credits']):
            raise RuntimeError(f'Native archive identity differs for {mode}')


def diagnostic_packages():
    original=read_json(OUTPUT/'package-identity.json')
    audit=read_json(OUTPUT/'motion-qa-identity.json')
    if audit['original_binary']!=original['binary'] or audit['binary']==original['binary']:
        raise RuntimeError('Expected the isolated matched native diagnostic runner')
    build=Path(audit['build']).resolve()
    if build.parent!=(ROOT/'.local').resolve() or not build.name.startswith('m01-west600-motion-qa'):
        raise RuntimeError('The diagnostic archive root is outside its workspace')
    packages={mode:Path(path) for mode,path in audit['packages'].items()}
    for mode,path in packages.items():
        if (path.parent.parent.resolve()!=build
                or digest(path/BINARY)!=audit['binary'] or pak_hashes(path)!=original['archives'][mode]):
            raise RuntimeError('Diagnostic archive executable or cooked data differs from its identity')
    return packages


def series(output,views,modes,packages):
    shoreline.POSES.update(POSES)
    shoreline.REGIONS.update(REGIONS)
    evidence={}
    for name in views:
        result={}
        evidence[name]=result
        positions={}
        for mode in modes:
            folder=output/f'{name}-{mode}'
            capture=shoreline.capture(name,packages[mode],folder)
            positions[mode]=capture['frames'][0]['pose']
            result[mode]=shoreline.analyze(name,folder,capture)
            print(name,mode,result[mode]['frame_count'],result[mode]['ranked']['near_black_pixels']['maximum'],flush=True)
        if len(positions)==2 and max(abs(a-b) for a,b in zip(positions['baseline'],positions['candidate']))>.02:
            raise RuntimeError(f'The paired native camera pose changed at {name}')
    write_json(output/'series.json',evidence)


def comparisons(output):
    results={}
    for name in read_json(output/'series.json'):
        first,second=(output/f'{name}-{mode}' for mode in PACKAGES)
        left,right=(read_json(folder/'capture.json')['frames'] for folder in (first,second))
        selections=[]
        for progress in (.18,.49,.76):
            a=left[round((len(left)-1)*progress)]
            b=min(right,key=lambda row:abs(a['world_seconds']-row['world_seconds']))
            gap=abs(a['world_seconds']-b['world_seconds'])
            if gap>.25:
                raise RuntimeError(f'No near-time packaged comparison frame at {name}, game time {a["world_seconds"]}')
            selections.append(dict(baseline=a['image'],candidate=b['image'],difference_s=gap))
        input_pngs=[folder/item[mode] for item in selections for folder,mode in zip((first,second),PACKAGES)]
        command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n']
        for path in input_pngs:
            command.extend(('-i',str(path)))
        filters=';'.join(f'[{i}:v]scale=960:540[s{i}]' for i in range(6))
        filters+=';[s0][s1]hstack[p0];[s2][s3]hstack[p1];[s4][s5]hstack[p2];[p0][p1][p2]vstack=3[grid]'
        subprocess.run([*command,'-filter_complex',filters,'-map','[grid]','-frames:v','1','-update','1',
            str(output/f'{name}-comparison.png')],check=True)
        results[name]=selections
    write_json(output/'comparison-times.json',results)


def average_shallows(output):
    """Compare persistent shoreline differences after averaging the matched live holds."""
    width,height=960,540
    tools=['ffmpeg','-hide_banner','-loglevel','error','-nostdin']
    results={}
    for scene in ('day','morning'):
        averages=[]
        for mode in PACKAGES:
            folder=output/f'shallows-{scene}-{mode}'
            frames=read_json(folder/'capture.json')['frames']
            command=[*tools,'-i',str(folder/'frame-%03d.png'),'-vf',f'scale={width}:{height}',
                '-pix_fmt','rgb24','-f','rawvideo','-']
            payload=subprocess.check_output(command)
            data=np.frombuffer(payload,dtype=np.uint8).reshape(len(frames),height,width,3)
            averages.append(data.mean(axis=0))
        before,after=averages
        difference=np.abs(after-before)
        triptych=np.concatenate((before,after,np.clip(difference*4.,0.,255.)),axis=1).round().astype(np.uint8)
        subprocess.run([*tools,'-n','-f','rawvideo','-pix_fmt','rgb24','-s',f'{3*width}x{height}','-i','-',
            '-frames:v','1','-update','1',str(output/f'shallows-{scene}-averaged.png')],input=triptych.tobytes(),check=True)
        results[scene]=dict(mean_absolute_rgb_delta=float(difference.mean()),
            p95_absolute_rgb_delta=float(np.quantile(difference,.95)),
            fraction_pixels_with_any_rgb_delta_above_12=float((difference.max(axis=2)>12.).mean()))
    write_json(output/'shallows-averaged.json',dict(results=results,
        note='Left is baseline, center candidate, right absolute channel difference multiplied by four. '
             'Averages include sky, sand and waves, and can show stable differences without identifying their cause.'))


def retain_west_series(output):
    """Index the four verified E−117 captures from a run stopped by the far pose guard."""
    results={}
    for name in ('west-day','west-morning'):
        evidence={}
        positions={}
        for mode in PACKAGES:
            folder=output/f'{name}-{mode}'
            capture,measured=(read_json(folder/f'{key}.json') for key in ('capture','measured'))
            positions[mode]=capture['frames'][0]['pose']
            if measured['pose']!=list(POSES[name]) or len(measured['samples'])!=capture['frame_count']:
                raise RuntimeError(f'Unable to validate the completed capture in {folder}')
            evidence[mode]={'frame_count':capture['frame_count'],'seconds':capture['sample_seconds'],
                'largest_gap':capture['max_gap_seconds'],'ranked':measured['ranking']}
        if max(abs(a-b) for a,b in zip(positions['baseline'],positions['candidate']))>.02:
            raise RuntimeError(f'The paired native camera pose changed at {name}')
        results[name]=evidence
    write_json(output/'series.json',results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','series','retain-west','comparisons','walk','dimensions'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--view',action='append',choices=POSES)
    parser.add_argument('--mode',action='append',choices=PACKAGES)
    parser.add_argument('--qa-views',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('A fresh simple output label is required')
    if args.action=='prepare':
        prepare()
        return
    require_identity()
    if args.qa_views and args.action!='series':
        parser.error('The extended diagnostic runner is only for fixed-camera series')
    if args.action=='retain-west':
        retain_west_series(OUTPUT/f'series-{args.run}')
        return
    if args.action=='comparisons':
        target=OUTPUT/f'series-{args.run}'
        comparisons(target)
        if (target/'shallows-day-candidate').is_dir():
            average_shallows(target)
        return
    output=OUTPUT/f'{args.action}-{args.run}'
    output.mkdir()
    modes=args.mode or tuple(PACKAGES)
    if args.action=='series':
        selected=args.view or [name for name in POSES if (not name.startswith('west-'))==args.qa_views]
        if any((not name.startswith('west-'))!=args.qa_views for name in selected):
            parser.error('The three western sites require --qa-views and E−117 uses the original executable')
        series(output,selected,modes,diagnostic_packages() if args.qa_views else PACKAGES)
    elif args.action=='walk':
        for mode in modes:
            moving_walk(PACKAGES[mode],output/mode)
            print(mode,'native walk complete',flush=True)
        if len(modes)==2:
            write_json(output/'common-window.json',common_walk_window(output))
    else:
        for mode in modes:
            renderer_dimensions(PACKAGES[mode],output/mode)
            print(mode,'renderer dimensions verified',flush=True)


if __name__=='__main__':
    main()
