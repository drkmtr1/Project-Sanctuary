"""Compare a bounded, source-conditioned canopy trial in an exact ParkFive copy."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import time

import numpy as np

from analyze_m01_central_shore_transition import image
import capture_m01_waterline_motion as motion
import check_m01_dry_wedge_lighting as timing
import check_m01_packaged_park_planting as packaged
from capture_m01_packaged_beach_views import check_png
from check_m01_pale_carbonate_sand import fixed_camera
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import frame, set_wave
from stage_m01_fine_sand_exposure import ready
import stage_m01_park_planting as park


ROOT,route,central,west=park.ROOT,park.route,park.central,park.west
TARGET=ROOT/'.local/ParkFiveCanopyQA'
PLAN=route.REPORTS/'m01-park-canopy-density-plan.json'
MANIFEST=route.REPORTS/'m01-park-canopy-density-clone.json'
SCRIPT=ROOT/'unreal/trial_m01_canopy_density.py'


def clone():
    park.guard()
    packaged.require_identity()
    if TARGET.parent.resolve()!=(ROOT/'.local').resolve() or TARGET.exists() or MANIFEST.exists():
        raise RuntimeError('Expected a fresh isolated canopy copy and manifest')
    original=central.files(park.TARGET)
    maps=west.read_json(park.OUTPUT/'reopen.json')['maps']
    if west.hashes(park.TARGET)!=maps:
        raise RuntimeError('ParkFive source maps do not match the certified package')
    TARGET.mkdir()
    shutil.copy2(park.TARGET/'Sanctuary.uproject',TARGET)
    for name in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(park.TARGET/name,TARGET/name,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    if central.files(TARGET)!=original:
        raise RuntimeError('The canopy copy must exactly match the original saved files')
    west.write_json(MANIFEST,dict(source=str(park.TARGET),target=str(TARGET),maps=maps,files=original))


def guard():
    receipt=west.read_json(MANIFEST)
    if (receipt['source']!=str(park.TARGET) or receipt['target']!=str(TARGET)
            or west.hashes(TARGET)!=receipt['maps'] or central.files(TARGET)!=receipt['files']
            or central.files(park.TARGET)!=receipt['files']):
        raise RuntimeError('A protected saved file changed during the canopy test')
    return receipt


def script(editor,operation,*args):
    editor.python(f'import runpy; f=runpy.run_path({str(SCRIPT)!r}); f[{operation!r}](*{[str(TARGET),*args]!r})')


def place(editor,scene,view):
    e,n,feet,heading,pitch=view
    fixed_camera(editor,dict(E=e,N=n,feet=feet,grid_heading_deg=heading),pitch)
    return scene,e,n,heading,pitch


def route_cameras():
    receipt=west.read_json(park.OUTPUT/'reopen.json')
    views={key:value for key,value in receipt['cameras']['day'].items() if not key.endswith('-root')}
    views['west-sea']=[-117.,186.,.97,315.,-17.]
    return views


def profile(editor,output,views,label,site):
    timing.CSV_ROOT=TARGET/'Saved/Profiling/CSV'
    place(editor,'day',views[site])
    result=[]
    for index,shown in enumerate((False,True,True,False)):
        script(editor,'show',shown)
        set_wave(editor,20.)
        time.sleep(6.)
        values=timing.wait_csv(editor,f'm01_canopy_{label}_{index}',output)
        result.append(dict(canopy=shown,stats=values))
        print('GPU profile',site,shown,values.get('GPUTime'),flush=True)
    return dict(site=site,samples=result)


def run(label,port,refined):
    receipt=guard()
    data=west.read_json(PLAN)
    for source in data['sources'].values():
        if park.digest(ROOT/source['path'])!=source['sha256']:
            raise RuntimeError('The verified park, canopy or route inputs changed')
    output=route.REPORTS/f'm01-park-canopy-density-{label}'
    output.mkdir()
    editor=motion.Editor(TARGET/'Sanctuary.uproject',port)
    views=route_cameras()
    frames,ground,plants={}, {}, {}
    measurements={}
    try:
        for scene in ('day','morning'):
            ready(lambda:route.load(editor,scene))
            try:
                path=output/f'{scene}-plants.json'
                ready(lambda:script(editor,'install',str(PLAN),views,str(path),refined))
                plants[scene]=west.read_json(path)
                if plants[scene]!=plants['day']:
                    raise RuntimeError('The source-selected canopy differs in the morning map')
                print(scene,'planted',len(plants[scene]['plants']),'native terrain-approved models',flush=True)
                with play_current(editor):
                    for mode,shown in (('baseline',False),('canopy',True)):
                        ready(lambda:script(editor,'show',shown))
                        ready(lambda:collision_traces(editor,output/f'{scene}-{mode}-ground.json',route.probe_plan()))
                        if shown:
                            ready(lambda:script(editor,'verify',str(path),str(output/f'{scene}-pawn.json')))
                        for name,pose in views.items():
                            tag=f'{scene}-{name}-{mode}'
                            frames[tag]=frame(editor,output,tag,place(editor,scene,pose))
                            print(tag,flush=True)
                    if scene=='day':
                        score=plants[scene]['projected_density']
                        measurements=profile(editor,output,views,label,max(score,key=score.get))
            finally:
                ready(lambda:script(editor,'remove'))
            ground[scene]=route.compare_probes(west.read_json(output/f'{scene}-baseline-ground.json'),
                west.read_json(output/f'{scene}-canopy-ground.json'))
    finally:
        guard()
    for scene in plants:
        for name in views:
            a,b=[frames[f'{scene}-{name}-{mode}']['snapshot'] for mode in ('baseline','canopy')]
            if (max(abs(x-y) for x,y in zip(a['camera'],b['camera']))>.002
                    or any(a[k]!=b[k] for k in ('waves','sun_pitch','material','sun_cast_shadows'))):
                raise RuntimeError(f'Matched water, light or camera drift in {scene} at {name}')
    west.write_json(output/'complete.json',dict(editor=editor.identity,maps=receipt['maps'],views=views,images=frames,
        native_ground=ground,planting=plants,performance=measurements))


def review(label):
    out=route.REPORTS/f'm01-park-canopy-density-{label}'
    names=list(west.read_json(out/'complete.json')['views'])
    base=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n']
    controls={}
    for scene in ('day','morning'):
        command=base.copy()
        layers=[]
        for index,name in enumerate(names):
            for i,mode in enumerate(('baseline','canopy')):
                command.extend(('-i',str(out/f'{scene}-{name}-{mode}.png')))
                k=index*2+i
                layers.append(f'[{k}:v]scale=640:-2[x{k}]')
            layers.append(f'[x{2*index}][x{2*index+1}]hstack[r{index}]')
        layers.append(''.join(f'[r{i}]' for i in range(len(names)))+f'vstack={len(names)}[pair]')
        subprocess.run([*command,'-filter_complex',';'.join(layers),'-map','[pair]','-frames:v','1','-update','1',
            str(out/f'{scene}-comparison.png')],check=True)
        for view in ('shore-control','west-sea'):
            before,after=[out/f'{scene}-{view}-{mode}.png' for mode in ('baseline','canopy')]
            width,height=check_png(before)
            if check_png(after)!=[width,height]:
                raise RuntimeError('The control frame size changed')
            difference=np.abs(image(before,width,height)-image(after,width,height))[round(.29*height):]
            controls[f'{scene}-{view}']=dict(mean_absolute_rgb=float(difference.mean()),
                p95_absolute_rgb=float(np.quantile(difference,.95)),
                proportion_pixels_above_15=float((difference.max(axis=2)>15.).mean()))
    west.write_json(out/'sea-controls.json',dict(checked=controls,
        method='RGB comparison below 29% of the fixed viewport height. Includes existing water and lighting differences.'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('clone','run','review'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--port',type=int,default=8021)
    parser.add_argument('--refined',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+',args.run):
        parser.error('Use a fresh simple run label')
    if args.action=='clone':
        clone()
    elif args.action=='review':
        review(args.run)
    else:
        run(args.run,args.port,args.refined)


if __name__=='__main__':
    main()
