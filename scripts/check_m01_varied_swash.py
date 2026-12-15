"""Compare the prior looping crest and a layered foam trial in the saved CentralShore clone."""

import argparse
from contextlib import contextmanager
import csv
import re
import shutil
import time

import numpy as np

import capture_m01_waterline_motion as motion
import check_m01_daylight_route as route
from check_m01_central_shore_transition import ground
from check_m01_packaged_central_shore import POSES
from check_m01_pale_carbonate_sand import fixed_camera
from stage_m01_central_shore import OUTPUT as CENTRAL, TARGET, asset_hashes, files, guard, ready
from stage_m01_daylight_50 import ROOT, hashes, read_json, write_json


TRIAL = ROOT/'unreal/trial_m01_varied_swash.py'
PRIOR = '/Game/GeneratedLocal/M01ShoreTransitionQA/MI_ShoreWash_CentralShore.MI_ShoreWash_CentralShore'
CLEAR = '/Water/Materials/WaterSurface/Water_Material_Ocean.Water_Material_Ocean'
MODES = ('clear','prior','varied')
CLOCKS = (2.6,3.92,8.4,9.72,14.2,15.52,20.0,21.32)
OWNER = ('owner-heading-day','owner-heading-morning')
EDGES = ('west-guide-day','east-guide-day','west-guide-morning','east-guide-morning')
CONTROLS = ('central-day','morning-shore','e462-day')
VIEW_GROUPS = {'day':('owner-heading-day','west-guide-day','east-guide-day','central-day','e462-day'),
               'morning':('owner-heading-morning','west-guide-morning','east-guide-morning','morning-shore')}


@contextmanager
def material(editor, mode):
    try:
        editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ocean, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
body = ocean.get_water_body_component()
saved = body.get_water_material()
assert saved.get_path_name()=={PRIOR!r}
unreal._m01_varied_restore = body,saved
choices = {{'prior':saved,'clear':unreal._m01_varied_clear,'varied':unreal._m01_varied_swash}}
new = choices[{mode!r}]
assert new
if new!=saved:
    body.set_water_material(new)
assert body.get_water_material()==new and body.get_water_material_instance()
''')
        time.sleep(3.)
        yield
    finally:
        editor.python('''
import unreal
if hasattr(unreal,'_m01_varied_restore'):
    body,saved = unreal._m01_varied_restore
    if body.get_water_material()!=saved:
        body.set_water_material(saved)
    del unreal._m01_varied_restore
''')


def clock(editor, mode, wave, foam):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime {wave}')
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.Water.OverrideWavesTime')-{wave})<.001
if {mode!='clear'!r}:
    ocean, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
    mid = ocean.get_water_body_component().get_water_material_instance()
    assert mid
    mid.set_scalar_parameter_value('M01SwashClock',{foam})
    mid.set_scalar_parameter_value('M01SwashLive',{float(wave<0.)})
    assert abs(mid.get_scalar_parameter_value('M01SwashClock')-{foam})<.001
    assert abs(mid.get_scalar_parameter_value('M01SwashLive')-{float(wave<0.)})<.001
''')


def place(editor,name):
    scene,east,north,z,heading,pitch = POSES[name]
    fixed_camera(editor,dict(E=east,N=north,feet=z-.96,grid_heading_deg=heading),pitch)
    return scene,east,north,heading,pitch


def series(editor, output, scene, mode, screen):
    names = ('owner-heading-day',) if screen else VIEW_GROUPS[scene]
    for name in names:
        plan = place(editor,name)
        motion.VIEWS[name] = plan
        phases = ((2.6,) if mode=='clear' else (2.6,8.4,14.2)) if screen else (
            (2.6,14.2) if mode=='clear' and name in OWNER else
            CLOCKS if mode!='clear' and name in OWNER else (3.92,))
        for phase in phases:
            clock(editor,mode,20.,phase)
            time.sleep(1.00)
            tag = f'{name}-{mode}-{phase:.2f}'
            pose = motion.snapshot(editor,output/f'{tag}.json',plan,20.)
            motion.capture(editor,pose['world_path'],output/f'{tag}.png')
        if not screen and mode!='clear' and name in OWNER+EDGES:
            clock(editor,mode,-1.,0.)
            time.sleep(2.)
            destination = output/f'motion-{mode}'
            destination.mkdir(exist_ok=True)
            motion.record(editor,destination,name,23. if name in OWNER else 11.,5.)
        print(name,mode,'complete',flush=True)


def profile_csv(editor, output, name):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w,'CsvProfile STARTFILE={name}.csv')
unreal.SystemLibrary.execute_console_command(w,'CsvProfile FRAMES=420')
''')
    path=TARGET/'Saved/Profiling/CSV'/f'{name}.csv'
    deadline=time.monotonic()+55.
    while time.monotonic()<deadline:
        if path.is_file():
            try:
                with path.open(newline='',encoding='utf-8-sig') as stream:
                    rows=list(csv.reader(stream))
            except PermissionError:
                rows=[]
            if len(rows)>=3 and rows[-1] and rows[-1][0]=='[HasHeaderRowAtEnd]':
                break
        time.sleep(.3)
    else:
        raise RuntimeError(f'Unreal did not finish its CSV profile: {path}')
    results=profile_values(rows,path)
    shutil.copyfile(path,output/path.name)
    return results


def profile_values(rows,path):
    first,header,frames=rows[0],rows[-2],rows[1:-2]
    if header[0]!='EVENTS' or len(frames)!=420:
        raise RuntimeError(f'Unexpected finalized profile size or header: {path}')
    # Late engine stats can extend the trailing header. Use the discovered frame
    # rows and verify the timing columns have retained their original indices.
    results={}
    for name in ('FrameTime','GPUTime','GPUTiming/FrameTime'):
        if name not in first:
            continue
        index=first.index(name)
        if header[index]!=name:
            raise RuntimeError(f'Timing column moved during the capture: {name}')
        times=np.asarray([float(row[index]) for row in frames],dtype=float)
        if not np.isfinite(times).all() or times.min()<=0.:
            raise RuntimeError(f'Missing engine frame samples for {name}')
        results[name]=dict(n=len(times),median_ms=float(np.median(times)),p95_ms=float(np.percentile(times,95.)))
    if not any(key in results for key in ('GPUTime','GPUTiming/FrameTime')):
        raise RuntimeError('The finalized CSV contains no GPU counter')
    return results


def profile(editor,output,run):
    evidence=[]
    for index,mode in enumerate(('prior','varied','varied','prior')):
        with material(editor,mode):
            pose = place(editor,'owner-heading-day')
            clock(editor,mode,-1.,0.)
            time.sleep(5.)
            shot = motion.snapshot(editor,output/f'profile-{run}-{index}-pose.json',pose)
            stats = profile_csv(editor,output,f'm01_varied_swash_{run}_{index}')
            evidence.append(dict(mode=mode,pose=shot,csv=stats))
            print('profile',mode,stats.get('GPUTime',stats.get('GPUTiming/FrameTime')),flush=True)
    return evidence


def same_camera(a,b):
    return (abs((a[3]-b[3]+180.)%360.-180.)<=.002
        and max(abs(a[index]-b[index]) for index in (0,1,2,4,5))<=.002)


def verify(output, screenshot_only):
    expected_waves = read_json(CENTRAL/'day-material-after.json')['wave_asset']
    rows = []
    for path in output.glob('*-*.json'):
        row = read_json(path)
        if 'camera' in row:
            rows.append((path,row))
    if not rows:
        raise RuntimeError('No matchable camera or wave snapshots')
    references={}
    for path,row in rows:
        name = path.stem.rsplit('-',2)[0]
        reference = references.setdefault(name,row)
        if (not same_camera(reference['camera'],row['camera']) or reference['waves']!=row['waves']
                or reference['sun_pitch']!=row['sun_pitch']):
            raise RuntimeError(f'Camera, sun or waves changed at {path.name}')
    if not screenshot_only:
        for path in output.glob('motion-*/*.json'):
            if path.name.endswith(('-before.json','-after.json')):
                continue
            info = read_json(path)
            name = path.stem
            ref = references[name]
            if (not same_camera(ref['camera'],info['before']['camera'])
                    or info['before']['waves']!=ref['waves'] or info['before']['sun_pitch']!=ref['sun_pitch']):
                raise RuntimeError(f'Live waves or camera changed at {name}')
            motion.sampled_clip(path.parent/name,info['frames'])
    return expected_waves


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True)
    parser.add_argument('--port',default=8021,type=int)
    parser.add_argument('--screen',action='store_true')
    parser.add_argument('--resume-morning',action='store_true',
        help='Reuse completed daytime captures after a failed profile and resume morning plus ABBA timing')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+',args.run):
        parser.error('Use a fresh simple run label')
    if args.resume_morning and args.screen:
        parser.error('A screen-only run cannot resume morning')
    guard()
    original = read_json(CENTRAL/'reopen.json')
    preserved = files(TARGET)
    if hashes(TARGET)!=original['maps'] or asset_hashes()!=original['assets']:
        raise RuntimeError('Unexpected saved CentralShore maps or materials')
    output = route.REPORTS/f'm01-varied-swash-{args.run}'
    label=args.run
    if args.resume_morning:
        completed = [output/f'{mode}-ground.json' for mode in ('prior','varied')]
        completed += [output/f'motion-{mode}'/f'{name}.json' for mode in ('prior','varied')
                      for name in VIEW_GROUPS['day'] if name in OWNER+EDGES]
        if not all(path.is_file() for path in completed) or (output/'complete.json').exists():
            raise RuntimeError('Expected an incomplete run with all daytime captures recorded')
        label += '_resume'
    else:
        output.mkdir()
    editor=motion.Editor(TARGET/'Sanctuary.uproject',args.port)
    comparison = {mode:read_json(output/f'{mode}-ground.json') for mode in ('prior','varied')} if args.resume_morning else {}
    performance = []
    try:
        ready(lambda: editor.python('import runpy; runpy.run_path('+repr(str(TRIAL))+
            ',init_globals={"RUN_TAG":'+repr(label)+'})'))
        editor.python(f'''
import unreal
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
unreal._m01_varied_clear = assets.load_asset({CLEAR!r})
assert unreal._m01_varied_clear
''')
        scenes=('day',) if args.screen else ('morning',) if args.resume_morning else ('day','morning')
        for scene in scenes:
            with motion.play(editor,scene):
                for mode in MODES:
                    with material(editor,mode):
                        if not args.screen and scene=='day' and mode!='clear':
                            comparison[mode]=ground(editor,output/f'{mode}-ground.json')
                        series(editor,output,scene,mode,args.screen)
        if not args.screen:
            with motion.play(editor,'day'):
                performance = profile(editor,output,label)
    finally:
        if files(TARGET)!=preserved:
            raise RuntimeError('The experiment altered a saved project file')
        guard()
    wave_asset=verify(output,args.screen)
    collision=(route.compare_probes(comparison['prior'],comparison['varied']) if comparison else None)
    write_json(output/'complete.json',dict(editor=editor.identity,wave_asset=wave_asset,
        source_maps=original['maps'],profile=performance,collision=collision))


if __name__=='__main__':
    main()
