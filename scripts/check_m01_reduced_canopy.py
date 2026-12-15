"""Recreate only the verified north and central canopy pockets for close review."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import time

import check_m01_canopy_density as density
import check_m01_packaged_park_planting as packaged_park
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import frame
from stage_m01_fine_sand_exposure import GAME, ready


ROOT,route,park,west,central=density.ROOT,density.route,density.park,density.west,density.central
SOURCE=park.TARGET
NAME='FallRecoveryTrialM01CanopyNorth'
TARGET=ROOT/'.local'/NAME
BACKUP=ROOT/'.local/backups/m01-canopy-north-before'
OUTPUT=route.REPORTS/'m01-canopy-north'
REDUCED=OUTPUT/'reduced-plan.json'
REFERENCE=route.REPORTS/'m01-park-canopy-density-mixed'
TARGET_VIEWS={'north-close':(-171.,125.,172.,-8.),'central-close':(-54.,110.,358.,-8.)}
GROUND=density.park.trial.GROUND


def original():
    park.guard()
    packaged_park.require_identity()
    saved=west.read_json(park.OUTPUT/'reopen.json')
    evaluated=west.read_json(REFERENCE/'complete.json')
    if west.hashes(SOURCE)!=saved['maps'] or evaluated['maps']!=saved['maps']:
        raise RuntimeError('The source must be the exact ParkFive map pair used for the canopy trial')
    return saved,evaluated


def clone():
    saved,evaluated=original()
    if (TARGET.parent.resolve()!=(ROOT/'.local').resolve() or BACKUP.parent.parent.resolve()!=(ROOT/'.local').resolve()
            or any(p.exists() for p in (TARGET,BACKUP,OUTPUT))):
        raise RuntimeError('Expected a new isolated copy, exact backups and a fresh report directory')
    plan=west.read_json(density.PLAN)
    for candidates in plan['candidates'].values():
        candidates['south']=[]
    for source in plan['sources'].values():
        if park.digest(ROOT/source['path'])!=source['sha256']:
            raise RuntimeError('The original audited source inputs changed')
    OUTPUT.mkdir()
    TARGET.mkdir()
    BACKUP.mkdir(parents=True)
    files=central.files(SOURCE)
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    for path in route.MAPS.values():
        duplicate=BACKUP/path
        duplicate.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SOURCE/path,duplicate)
    if central.files(TARGET)!=files or west.hashes(BACKUP)!=saved['maps']:
        raise RuntimeError('Clone or map backup differs from the source')
    west.write_json(REDUCED,plan)
    reference={scene:[row for row in inventory['plants'] if row['band'] in ('north','central')]
        for scene,inventory in evaluated['planting'].items()}
    if any(len(items)!=7 or sum(row['kind']=='tree' for row in items)!=4 for items in reference.values()):
        raise RuntimeError('The reviewed north and central pockets must contain exactly four trees and three shrubs')
    west.write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        maps=saved['maps'],files=files,binary=park.digest(SOURCE/GAME),reference=reference,plan_sha=park.digest(REDUCED)))


def guard(saved=False):
    record=west.read_json(OUTPUT/'clone.json')
    current=central.files(TARGET)
    if saved:
        for scene,path in route.MAPS.items():
            if path.as_posix() not in current:
                raise RuntimeError('A candidate map is missing')
            current[path.as_posix()]=record['maps'][scene]
    if (record['source']!=str(SOURCE) or record['target']!=str(TARGET) or record['backup']!=str(BACKUP)
            or central.files(SOURCE)!=record['files'] or current!=record['files'] or west.hashes(BACKUP)!=record['maps']
            or park.digest(REDUCED)!=record['plan_sha'] or park.digest(TARGET/GAME)!=record['binary']):
        raise RuntimeError('A protected saved file, backup, reference plan or binary changed')
    return record


def plan_cameras(editor,path):
    inherited=density.route_cameras()
    views={key:inherited[key] for key in ('north','central','shore-control','west-sea')}
    editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
result={views!r}
for name,(e,n,heading,pitch) in {TARGET_VIEWS!r}.items():
    trace=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(e*100.,-n*100.,1400.),
        unreal.Vector(e*100.,-n*100.,-250.),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
    hit=trace.to_dict() if trace else {{}}
    assert hit.get('blocking_hit') and hit['hit_actor'].get_actor_label() in {GROUND!r}, (name,hit)
    feet=hit['impact_point'].z/100.
    assert feet>=1.18 and hit['impact_normal'].z>.8, (name,feet)
    result[name]=[e,n,feet,heading,pitch]
with open({str(path)!r},'x',encoding='utf-8') as handle:
    json.dump(result,handle,indent=2)
''')
    return west.read_json(path)


def place_grounded(editor,scene,pose,output):
    e,n,feet,heading,pitch=pose
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
pc=unreal.GameplayStatics.get_player_controller(w,0)
p.character_movement.stop_movement_immediately()
p.set_actor_enable_collision(True)
half=p.capsule_component.get_scaled_capsule_half_height()
assert p.set_actor_location(unreal.Vector({e*100!r},{-n*100!r},{feet*100!r}+half+4.),False,True)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
pc.set_control_rotation(unreal.Rotator(pitch={pitch!r},yaw={(heading-90.)%360.!r},roll=0.))
''')
    time.sleep(2.)
    editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
l=p.get_actor_location()
half=p.capsule_component.get_scaled_capsule_half_height()
feet=(l.z-half)/100.
assert p.character_movement.is_moving_on_ground() and abs(feet-{feet!r})<.08, (l,feet)
assert abs(l.x/100.-{e!r})<.02 and abs(-l.y/100.-{n!r})<.02, l
with open({str(output)!r},'x',encoding='utf-8') as handle:
    json.dump(dict(feet=feet,e=l.x/100.,n=-l.y/100.,grounded=True),handle,indent=2)
''')
    return scene,e,n,heading,pitch


def trial_plants(editor,output,scene,record):
    path=output/f'{scene}-plants.json'
    ready(lambda:density.script(editor,'install',str(REDUCED),density.route_cameras(),str(path),True))
    got=west.read_json(path)
    if got['plants']!=record['reference'][scene]:
        raise RuntimeError(f'The two exact reviewed pockets did not reproduce in {scene}')
    return path


def trial_run(label,port):
    record=guard()
    output=OUTPUT/f'trial-{label}'
    output.mkdir()
    editor=density.motion.Editor(TARGET/'Sanctuary.uproject',port)
    density.TARGET=TARGET
    data,ground,view_plans={}, {}, {}
    perf={}
    try:
        for scene in ('day','morning'):
            ready(lambda:route.load(editor,scene))
            views=ready(lambda:plan_cameras(editor,output/f'{scene}-cameras.json'))
            view_plans[scene]=views
            try:
                plants=trial_plants(editor,output,scene,record)
                with play_current(editor):
                    for mode,on in (('baseline',False),('canopy',True)):
                        ready(lambda:density.script(editor,'show',on))
                        ready(lambda:collision_traces(editor,output/f'{scene}-{mode}-ground.json',route.probe_plan()))
                        if on:
                            ready(lambda:density.script(editor,'verify',str(plants),str(output/f'{scene}-pawn.json')))
                        for name,pose in views.items():
                            tag=f'{scene}-{name}-{mode}'
                            if name.endswith('close'):
                                actual=place_grounded(editor,scene,pose,output/f'{tag}-grounded.json')
                            else:
                                actual=density.place(editor,scene,pose)
                            data[tag]=frame(editor,output,tag,actual)
                            print(tag,flush=True)
                    if scene=='day':
                        perf=density.profile(editor,output,views,label,'central-close')
            finally:
                ready(lambda:density.script(editor,'remove'))
            ground[scene]=route.compare_probes(west.read_json(output/f'{scene}-baseline-ground.json'),
                west.read_json(output/f'{scene}-canopy-ground.json'))
    finally:
        guard()
    for scene,views in view_plans.items():
        for name in views:
            a,b=[data[f'{scene}-{name}-{mode}']['snapshot'] for mode in ('baseline','canopy')]
            if (max(abs(x-y) for x,y in zip(a['camera'],b['camera']))>.003
                    or any(a[k]!=b[k] for k in ('waves','sun_pitch','material','sun_cast_shadows'))):
                raise RuntimeError(f'The matched camera or existing sea/light changed at {scene} {name}')
    west.write_json(output/'complete.json',dict(editor=editor.identity,view_plans=view_plans,
        images=data,ground=ground,perf=perf,maps=record['maps']))


def panels(output,scene,names,modes,width):
    command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n']
    filters=[]
    for row,name in enumerate(names):
        for column,mode in enumerate(modes):
            k=2*row+column
            command.extend(('-i',str(output/f'{scene}-{name}-{mode}.png')))
            filters.append(f'[{k}:v]scale={width}:-2[x{k}]')
        filters.append(f'[x{2*row}][x{2*row+1}]hstack[r{row}]')
    filters.append(''.join(f'[r{i}]' for i in range(len(names)))+f'vstack={len(names)}[pair]')
    tag='close' if names[0].endswith('close') else 'context'
    subprocess.run([*command,'-filter_complex',';'.join(filters),'-map','[pair]','-frames:v','1','-update','1',
        str(output/f'{scene}-{tag}.png')],check=True)


def review(label):
    output=OUTPUT/f'trial-{label}'
    west.read_json(output/'complete.json')
    for scene in ('day','morning'):
        for names in (('north-close','central-close'),('north','central','shore-control','west-sea')):
            panels(output,scene,names,('baseline','canopy'),640)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('clone','trial','review'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+',args.run):
        parser.error('Expected a simple unused trial label')
    if args.action=='clone':
        clone()
    elif args.action=='review':
        review(args.run)
    else:
        trial_run(args.run,args.port)
