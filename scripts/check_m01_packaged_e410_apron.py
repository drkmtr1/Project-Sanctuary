"""Validate the separate E410 apron package against the original SurfWest archive."""

import argparse
import csv
from pathlib import Path
import re

import check_m01_packaged_central_shore as shoreline
import check_m01_packaged_pale_carbonate_sand as native
import check_m01_packaged_park_planting as planted
import check_m01_packaged_west_zone as west_measure
import stage_m01_e410_source_apron as stage


ROOT,SOURCE,TARGET,OUTPUT=stage.ROOT,stage.SOURCE,stage.TARGET,stage.OUTPUT
route,west,digest=stage.route,stage.west,stage.digest
PACKAGES={'baseline':stage.trial.surf.ARCHIVE,'candidate':ROOT/f'.local/package-{stage.NAME}/Windows'}
COOKED=Path('Saved/Cooked/Windows/Sanctuary')
SITES=('corner','west','east')
SCENES=('day','morning')
PROTECTED={
    Path('Content/ThirdPartyLocal/Commons'):('SeaWaves_Loop',),
    Path('Content/GeneratedLocal/NOAA'):('Trial_ContinuousCoarse','Trial_E1045PairedBed'),
    **west_measure.COOKED_ASSETS,
}


def files(root, relative, stem):
    return {item.name:digest(item) for item in (root/COOKED/relative).glob(stem+'.*') if item.is_file()}


def prepare():
    record=stage.guard()
    reopened=west.read_json(OUTPUT/'reopen.json')
    if west.hashes(TARGET)!=reopened['maps'] or any(digest(p/native.BINARY)!=record['game'] for p in PACKAGES.values()):
        raise RuntimeError('Expected the verified maps and their shared native executable')
    archives={mode:native.pak_hashes(path) for mode,path in PACKAGES.items()}
    prior=west.read_json(stage.trial.surf.OUTPUT/'listen-candidate-qa-gain/run.json')['archives']
    if archives['baseline']!=prior or archives['candidate']==prior:
        raise RuntimeError('The baseline archive or separately cooked candidate differs from expectations')
    credits=digest(native.CREDITS)
    if any(digest((p/native.BINARY).parent/'CREDITS.md')!=credits for p in PACKAGES.values()):
        raise RuntimeError('Packaged provenance changed')
    protected={}
    for relative,stems in PROTECTED.items():
        for stem in stems:
            old,new=(files(project,relative,stem) for project in (SOURCE,TARGET))
            if not old or old!=new:
                raise RuntimeError(f'The existing cooked asset changed: {stem}')
            protected.update({(relative/key).as_posix():value for key,value in old.items()})
    maps={}
    for scene,relative in route.MAPS.items():
        old,new=(files(project,relative.parent,relative.stem) for project in (SOURCE,TARGET))
        if not old or not new or old==new:
            raise RuntimeError(f'The modified {scene} level is missing from the candidate cook')
        maps[scene]=dict(baseline=old,candidate=new)
    relative=Path(stage.ASSET)
    apron=files(TARGET,relative.parent,relative.stem)
    if not apron or files(SOURCE,relative.parent,relative.stem):
        raise RuntimeError('The new apron asset is missing or the original already contains it')
    west.write_json(OUTPUT/'package-identity.json',dict(binary=record['game'],credits=credits,maps=reopened['maps'],
        archives=archives,protected=protected,cooked_maps=maps,cooked_apron=apron))


def identity():
    r=west.read_json(OUTPUT/'package-identity.json')
    if west.hashes(TARGET)!=r['maps']:
        raise RuntimeError('Candidate map identity changed')
    for mode,p in PACKAGES.items():
        exe=p/native.BINARY
        if (digest(exe)!=r['binary'] or native.pak_hashes(p)!=r['archives'][mode]
                or digest(exe.parent/'CREDITS.md')!=r['credits']):
            raise RuntimeError(f'Packaged {mode} identity changed')


def motion(output):
    plans=west.read_json(OUTPUT/'reopen.json')['poses']
    zones={
        'corner': [[.015,.36],[.66,.36],[.65,.56],[.58,.81],[.015,.88]],
        'west': [[.015,.36],[.985,.36],[.985,.90],[.015,.90]],
        'east': [[.015,.36],[.985,.36],[.985,.90],[.015,.90]],
    }
    shoreline.REGIONS.update(zones)
    result={}
    for scene in SCENES:
        for site in SITES:
            name=f'{site}-{scene}'
            key='corner' if site=='corner' else f'{site}-end'
            shoreline.POSES[name]=(scene,*plans[scene][key])
            views={}
            positions={}
            for mode,path in PACKAGES.items():
                directory=output/f'{name}-{mode}'
                capture=shoreline.capture(name,path,directory)
                positions[mode]=capture['frames'][0]['pose']
                views[mode]=shoreline.analyze(name,directory,capture)
                print(name,mode,views[mode]['frame_count'],'native frames',flush=True)
            a,b=(positions[mode] for mode in PACKAGES)
            if max(abs(u-v) for u,v in zip(a,b))>.02:
                raise RuntimeError(f'The paired camera pose changed: {name}')
            result[name]=views
    west.write_json(output/'series.json',result)
    west_measure.comparisons(output)


def cooked_footing(output):
    positions={}
    for scene in SCENES:
        rows=west.read_json(OUTPUT/'pawn-crossing'/f'{scene}-frames.json')
        # The native capture plan requires at least 1 m at the input view.
        # Select a measured dry patch sample beyond the actual coarse seam.
        apron=max((row for row in rows if row['e']>-403.9 and row['feet']>1.025),key=lambda row:row['e'])
        plan={name:[row['e'],row['n'],row['feet'],88.,-12.]
              for name,row in [('coarse-side',rows[0]),('apron-side',apron)]}
        positions[scene]=planted.views(output/scene,scene,plan,PACKAGES['candidate'])
        print(scene,'both sides of the cooked seam supported the native pawn',flush=True)
    west.write_json(output/'complete.json',positions)


def walk(output, selected_mode):
    for mode in (selected_mode,) if selected_mode else PACKAGES:
        native.moving_walk(PACKAGES[mode],output/mode)
        print(mode,'native full beach traverse complete',flush=True)
    if not selected_mode:
        west.write_json(output/'common-window.json',native.common_walk_window(output))


def engine_walk(output):
    profile=native.profile
    audit=west.read_json(profile.AUDIT)
    verified=west.read_json(profile.VERIFIED_RUN/'summary.json')
    if not verified['passed'] or digest(profile.AUDIT)!=verified['audit_sha256']:
        raise RuntimeError('Expected the inherited certified native route')
    plan=profile.VERIFIED_RUN/'route.csv'
    for mode in ('candidate','baseline'):
        package=PACKAGES[mode]
        directory=output/mode
        directory.mkdir()
        native.play(package,'day',[
            f'-SanctuaryBeachTraverse={plan}',f'-SanctuaryBeachTraverseReport={directory/"route-frames.csv"}',
            '-ExecCmds=CsvProfile FRAMES=11000'],directory/'traverse.log',230)
        print(mode,'native route and engine CSV collection returned',flush=True)
    engine_results(output)


def engine_results(output):
    profile=native.profile
    audit=west.read_json(profile.AUDIT)
    result={}
    for mode in PACKAGES:
        directory=output/mode
        log=(directory/'traverse.log').read_text(encoding='utf-8',errors='replace')
        adapter=re.search(r'LogRHI:\s+Name: ([^\r\n]+)',log)
        passed='LogSanctuaryBeachTraverse: Display: PASS:' in log
        if not passed or not adapter or 'Radeon' not in adapter.group(1):
            raise RuntimeError(f'The moving {mode} log lacks the native Radeon pass')
        frames=directory/'route-frames.csv'
        route_result=profile.summarize({'frames':profile.read_frames(frames),'ended':passed,
                                        'interruption':None},audit,profile.DURATION_S)
        route_result['limitations']=('Hidden native Win64 Development with synthetic movement, '
                                     'muted audio and one initial placement. Ground contact is sampled. '
                                     'Engine GPU and frame durations do not establish displayed frame rates.')
        if not route_result['passed']:
            raise RuntimeError(f'The instrumented {mode} native route failed')
        found=list((directory/'user').rglob('*.csv'))
        if len(found)!=1:
            raise RuntimeError(f'Expected exactly one engine CSV for {mode}, found {found}')
        with found[0].open(newline='',encoding='utf-8-sig') as source:
            rows=list(csv.DictReader(source))
        if len(rows)<11000 or rows[-1].get('EVENTS')!='[HasHeaderRowAtEnd]':
            raise RuntimeError(f'Unfinished engine CSV: {found[0]}')
        elapsed=0.
        window={'FrameTime':[],'GPUTime':[]}
        for row in rows:
            try:
                frame=float(row['FrameTime'])
                gpu=float(row['GPUTime']) if row['GPUTime'] else 0.
            except (KeyError,ValueError,TypeError):
                continue
            elapsed+=frame*.001
            if 30.<=elapsed<90.:
                window['FrameTime'].append(frame)
                window['GPUTime'].append(gpu)
        if elapsed<90. or min(window['GPUTime'],default=0.)<=0.:
            raise RuntimeError(f'Insufficient continuous warm GPU timing: {found[0]}')
        timings={key:dict(samples=len(values),median_ms=float(native.np.median(values)),
                          p95_ms=float(native.np.percentile(values,95)),
                          p99_ms=float(native.np.percentile(values,99)),
                          above_33_333_ms=sum(value>33.333 for value in values))
                 for key,values in window.items()}
        result[mode]=dict(adapter=adapter.group(1).strip(),source_csv=str(found[0].relative_to(output)),
                          engine_csv_elapsed_s=elapsed,window_s=[30,90],timings=timings,walk=route_result)
        print(mode,'native route and Unreal GPU CSV passed',timings,flush=True)
    west.write_json(output/'verified-window.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','motion','footing','walk','dimensions','engine-walk','engine-summary'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--mode',choices=tuple(PACKAGES))
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple report label')
    if args.mode and args.action!='walk':
        parser.error('--mode applies only to walk')
    if args.action=='prepare':
        prepare()
    elif args.action=='engine-summary':
        identity()
        engine_results(OUTPUT/f'engine-walk-{args.run}')
    else:
        identity()
        output=OUTPUT/f'{args.action}-{args.run}'
        output.mkdir()
        if args.action=='dimensions':
            native.renderer_dimensions(PACKAGES['candidate'],output/'candidate')
        elif args.action=='walk':
            walk(output,args.mode)
        elif args.action=='engine-walk':
            engine_walk(output)
        else:
            {'motion':motion,'footing':cooked_footing}[args.action](output)
