"""Compare the original West600 and isolated ParkFive Development packages."""

import argparse
import csv
from pathlib import Path
import re
import subprocess

import check_m01_packaged_pale_carbonate_sand as native
import check_m01_packaged_west_zone as prior
from capture_m01_packaged_beach_views import check_png
from stage_m01_fine_sand_exposure import GAME
from stage_m01_park_planting import NAME, OUTPUT, ROOT, SOURCE, TARGET, approved, digest, guard, west


PACKAGES={'baseline':prior.PACKAGES['candidate'],'candidate':ROOT/f'.local/package-{NAME}/Windows'}
COOKED=prior.COOKED
ASSETS=(Path('Content/ThirdPartyLocal/FreeGame3D/CoconutPalm'),Path('Content/ThirdPartyLocal/PolyHaven/Searsia'))


def cooked_assets(project):
    files={}
    for folder in ASSETS:
        assets={p.relative_to(project/COOKED).as_posix():digest(p) for p in (project/COOKED/folder).rglob('*') if p.is_file()}
        if not any(path.endswith('.uasset') for path in assets):
            raise RuntimeError(f'Existing vegetation needed in the cook: {folder}')
        files.update(assets)
    for folder,names in prior.COOKED_ASSETS.items():
        for asset in names:
            files.update({p.relative_to(project/COOKED).as_posix():digest(p)
                for p in (project/COOKED/folder).glob(asset+'.*') if p.is_file()})
    return files


def prepare():
    original=guard()
    prior.require_identity()
    loaded=west.read_json(OUTPUT/'reopen.json')
    if west.hashes(TARGET)!=loaded['maps'] or any(digest(directory/native.BINARY)!=original['binary'] for directory in PACKAGES.values()):
        raise RuntimeError('The same native Development binary and verified saved maps are required')
    original_cook,new_cook=(cooked_assets(project) for project in (SOURCE,TARGET))
    if original_cook!=new_cook:
        raise RuntimeError('A credited vegetation, water, guide or damp-sand asset changed during the cook')
    maps={}
    for name,path in west.route.MAPS.items():
        entries={key:{p.name:digest(p) for p in (project/COOKED/path.parent).glob(path.stem+'.*') if p.is_file()}
            for key,project in zip(PACKAGES,(SOURCE,TARGET))}
        if not entries['baseline'] or not entries['candidate'] or entries['baseline']==entries['candidate']:
            raise RuntimeError(f'Missing the distinct saved {name} map in the cook')
        maps[name]=entries
    data={mode:native.pak_hashes(path) for mode,path in PACKAGES.items()}
    source=west.read_json(prior.OUTPUT/'package-identity.json')
    if data['baseline']!=source['archives']['candidate'] or data['baseline']==data['candidate']:
        raise RuntimeError('Original West600 and separate ParkFive cooked archives are needed')
    west.write_json(OUTPUT/'package-identity.json',dict(binary=original['binary'],maps=loaded['maps'],
        archives=data,cooked_assets=original_cook,cooked_maps=maps,credits=digest(native.CREDITS)))


def require_identity():
    receipt=west.read_json(OUTPUT/'package-identity.json')
    if west.hashes(TARGET)!=receipt['maps'] or digest(TARGET/GAME)!=receipt['binary']:
        raise RuntimeError('The saved ParkFive maps or native executable changed')
    for mode,path in PACKAGES.items():
        executable=path/native.BINARY
        if (digest(executable)!=receipt['binary'] or native.pak_hashes(path)!=receipt['archives'][mode]
                or digest(executable.parent/'CREDITS.md')!=receipt['credits']):
            raise RuntimeError(f'The {mode} package identity changed')


def views(folder, scene, cameras, package):
    folder.mkdir()
    plan=folder/'views.csv'
    with plan.open('x',newline='',encoding='ascii') as stream:
        rows=[[name,e,n,z,(heading-90.)%360.,pitch] for name,(e,n,z,heading,pitch) in cameras.items()]
        csv.writer(stream).writerows([['SANCTUARY_VISUAL_V1'],*rows])
    flags=['-ExecCmds=r.Water.OverrideWavesTime 20',f'-SanctuaryBeachVisualAudit={plan}',
        f'-SanctuaryBeachVisualOutput={folder}']
    if scene=='morning':
        flags.append('-SanctuarySandVisualMorning')
    log,adapter=native.play(package,scene,flags,folder/'capture.log',105)
    if ('LogSanctuaryBeachVisualAudit: Display: PASS:' not in log
            or not re.search(r'r\.Water\.OverrideWavesTime\s*=\s*"?20\b',log)):
        raise RuntimeError(f'The unmodified native grounded screenshot runner failed in {folder}')
    fields=('E','N','feet','eye','azimuth','pitch','fov','world')
    pattern=r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)'+''.join(fr' {key}=(-?[\d.]+)' for key in fields)
    positions={name:dict(zip(fields,map(float,values))) for name,*values in re.findall(pattern,log)}
    if tuple(positions)!=tuple(cameras):
        raise RuntimeError('The grounded camera list is incomplete')
    for name,row in positions.items():
        image=folder/f'{name}.png'
        e,n,feet,heading,pitch=cameras[name]
        if (check_png(image)!=[1920,1080] or max(abs(row['E']-e),abs(row['N']-n))>.2
                or abs(row['feet']-feet)>.08 or abs((row['azimuth']+90.-heading+180.)%360.-180.)>.02
                or abs(row['pitch']-pitch)>.02):
            raise RuntimeError(f'Native camera did not stay at the audited ground pose: {name}, {row}')
        row['image_sha256']=digest(image)
    west.write_json(folder/'capture.json',dict(adapter=adapter,dimensions=[1920,1080],grounded=positions))
    return positions


def paired_grid(output,scene,names):
    command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n']
    filters=[]
    for index,name in enumerate(names):
        for column,mode in enumerate(PACKAGES):
            slot=index*2+column
            command.extend(('-i',str(output/f'{scene}-{mode}'/f'{name}.png')))
            filters.append(f'[{slot}:v]scale=640:360[x{slot}]')
        filters.append(f'[x{index*2}][x{index*2+1}]hstack[r{index}]')
    filters.append(''.join(f'[r{i}]' for i in range(len(names)))+f'vstack={len(names)}[grid]')
    key='roots' if names[0].endswith('root') else 'contexts'
    subprocess.run([*command,'-filter_complex',';'.join(filters),'-map','[grid]','-frames:v','1','-update','1',
        str(output/f'{scene}-{key}.png')],check=True)


def screenshots(output):
    cameras=west.read_json(OUTPUT/'reopen.json')['cameras']
    results={}
    for scene in ('day','morning'):
        recordings={}
        for mode,package in PACKAGES.items():
            recordings[mode]=views(output/f'{scene}-{mode}',scene,cameras[scene],package)
            print(scene,mode,len(recordings[mode]),'grounded 1080p frames',flush=True)
        for name in cameras[scene]:
            a,b=(recordings[mode][name] for mode in PACKAGES)
            if max(abs(a[key]-b[key]) for key in ('E','N','feet','eye','azimuth','pitch','fov'))>.02:
                raise RuntimeError(f'The paired grounded camera changed at {scene} {name}')
        for names in (('north','central','south','shore-control'),('north-root','central-root')):
            paired_grid(output,scene,names)
        results[scene]=recordings
    west.write_json(output/'comparison.json',results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','views','walk','dimensions'))
    parser.add_argument('--run',default='radeon')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple run label')
    if args.action=='prepare':
        prepare()
        return
    require_identity()
    output=OUTPUT/f'{args.action}-{args.run}'
    output.mkdir()
    if args.action=='views':
        screenshots(output)
    elif args.action=='walk':
        for mode,package in PACKAGES.items():
            native.moving_walk(package,output/mode)
            print(mode,'native walk complete',flush=True)
        west.write_json(output/'common-window.json',native.common_walk_window(output))
    else:
        native.renderer_dimensions(PACKAGES['candidate'],output/'candidate')


if __name__=='__main__':
    main()
