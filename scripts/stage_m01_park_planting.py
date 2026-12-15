"""Stage only the five reviewed West600 plants and fitted trunk collision."""

import argparse
from pathlib import Path
import shutil
import time

import check_m01_packaged_west_zone as packaged_west
import check_m01_park_vegetation as trial
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import snapshot_zone
from stage_m01_fine_sand_exposure import GAME, ready
import stage_m01_west_zone as west


ROOT,route,central,digest=west.ROOT,west.route,west.central,west.digest
SOURCE=west.TARGET
NAME='FallRecoveryTrialM01ParkFive'
TARGET=ROOT/'.local'/NAME
BACKUP=ROOT/'.local/backups/m01-park-five-before'
OUTPUT=route.REPORTS/'m01-park-five-saved'
REVIEW=route.REPORTS/'m01-west600-planting-pockets'
TRUNK='M01 Palm Trunk Collision '
PLANT=trial.PREFIX
TRUNK_SCRIPT=ROOT/'unreal/stage_m01_park_trunk_colliders.py'
NEAR_VIEWS={'north-root':(-217.,126.,104.,-16.),'central-root':(-48.,113.,112.,-18.),
    'shore-control':(266.990641,-57.813487,88.,-13.)}


def approved():
    saved=west.read_json(west.OUTPUT/'reopen.json')
    runs=west.read_json(REVIEW/'complete.json')
    plan=west.read_json(trial.PLAN)
    if west.hashes(SOURCE)!=saved['maps'] or runs['maps']!=saved['maps']:
        raise RuntimeError('The five-plant evaluation requires the exact verified West600 source')
    for record in plan['sources'].values():
        if digest(ROOT/record['path'])!=record['sha256']:
            raise RuntimeError('An audited geographic input changed')
    for scene,inventory in runs['inventory'].items():
        plants=inventory['plants']
        if (len(plants)!=5 or sum(row['canopy_class']==1 for row in plants)!=2
                or min(row['route_clearance_m'] for row in plants)<16.
                or min(row['park_clearance_m'] for row in plants)<12.
                or runs['collision'][scene]['trace_count']!=186):
            raise RuntimeError('The five reviewed plants, public cells and collision receipts are required')
    return saved,runs,plan


def stage():
    west.guard()
    packaged_west.require_identity()
    saved,_,_=approved()
    local=(ROOT/'.local').resolve()
    if TARGET.parent.resolve()!=local or BACKUP.parent.parent.resolve()!=local:
        raise RuntimeError('The candidate and map backups must reside in the local workspace')
    if any(path.exists() for path in (TARGET,BACKUP,OUTPUT)):
        raise FileExistsError('Expected a fresh planting candidate, exact backups and new evidence folder')
    files=central.files(SOURCE)
    OUTPUT.mkdir()
    TARGET.mkdir()
    BACKUP.mkdir(parents=True)
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for name in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/name,TARGET/name,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    for path in route.MAPS.values():
        destination=BACKUP/path
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SOURCE/path,destination)
    if central.files(TARGET)!=files or west.hashes(BACKUP)!=saved['maps']:
        raise RuntimeError('The isolated project or backups differ from the West600 copy')
    west.write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        original_maps=saved['maps'],source_files=files,binary=digest(SOURCE/GAME)))


def guard():
    record=west.read_json(OUTPUT/'clone.json')
    saved,_,_=approved()
    candidate=central.files(TARGET)
    for scene,path in route.MAPS.items():
        if path.as_posix() not in candidate:
            raise RuntimeError('A candidate map is missing')
        candidate[path.as_posix()]=record['original_maps'][scene]
    if (record['source']!=str(SOURCE) or record['target']!=str(TARGET) or record['backup']!=str(BACKUP)
            or record['original_maps']!=saved['maps'] or west.hashes(BACKUP)!=saved['maps']
            or central.files(SOURCE)!=record['source_files'] or candidate!=record['source_files']
            or digest(SOURCE/GAME)!=record['binary'] or digest(TARGET/GAME)!=record['binary']):
        raise RuntimeError('A protected West600 copy, map backup or native binary changed')
    return record


def check_trunks(editor,operation,inventory,path,installed=None,pie=False):
    code=f'import runpy; demo=runpy.run_path({str(TRUNK_SCRIPT)!r}); '
    if operation=='stage':
        args=[str(TARGET),inventory,str(path)]
    else:
        args=[str(TARGET),inventory,installed,str(path),pie]
    editor.python(code+f'demo[{operation!r}](*{args!r})')
    return west.read_json(path)


def camera_plan(editor,inventory,path):
    inherited={name:pose for name,pose in inventory['cameras'].items() if name!='sea-control'}
    editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
planned={inherited!r}
for name,(e,n,heading,pitch) in {NEAR_VIEWS!r}.items():
    hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(e*100.,-n*100.,1200.),
        unreal.Vector(e*100.,-n*100.,-250.),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
    fields=hit.to_dict() if hit else {{}}
    assert fields.get('blocking_hit') and fields['hit_actor'].get_actor_label() in {trial.GROUND!r}, (name,fields)
    feet=fields['impact_point'].z/100.
    assert feet>=1. and feet<15., (name,feet)
    planned[name]=[e,n,feet,heading,pitch]
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(planned,stream,indent=2)
''')
    return west.read_json(path)


def install(port):
    record=guard()
    _,runs,plan=approved()
    if west.hashes(TARGET)!=record['original_maps']:
        raise RuntimeError('Start the planting install from the exact copied West600 maps')
    editor=central.Editor(TARGET/'Sanctuary.uproject',port)
    trial.TARGET=TARGET
    evidence=OUTPUT/f'installed-{time.time_ns()}'
    evidence.mkdir()
    for scene in ('day','morning'):
        ready(lambda:route.load(editor,scene))
        editor.python(f'''
import unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for actor in sub.get_all_level_actors():
    if actor.get_actor_label().startswith(({PLANT!r},{TRUNK!r})):
        assert sub.destroy_actor(actor)
''')
        plants=ready(lambda:trial.plants(editor,evidence/f'{scene}-plants.json',plan['pockets'],True))
        if plants!=runs['inventory'][scene]:
            raise RuntimeError(f'The exact five reviewed visual transforms failed to reproduce in {scene}')
        built=ready(lambda:check_trunks(editor,'stage',plants,evidence/f'{scene}-trunks.json'))
        ready(lambda:check_trunks(editor,'verify',plants,evidence/f'{scene}-editor-contact.json',built))
        editor.python(f'''
import unreal
from pathlib import Path
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not levels.is_in_play_in_editor() and w.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert levels.save_current_level()
''')
        print(scene,'five plants and four fitted capsules saved',flush=True)
    guard()
    maps=west.hashes(TARGET)
    if any(sha==record['original_maps'][key] for key,sha in maps.items()):
        raise RuntimeError('Both copied maps must record the guarded placement')
    west.write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=maps,evidence=str(evidence)))


def verify(port):
    guard()
    _,runs,_=approved()
    installed=west.read_json(OUTPUT/'install.json')
    editor=central.Editor(TARGET/'Sanctuary.uproject',port)
    if west.hashes(TARGET)!=installed['maps'] or editor.identity['processId']==installed['editor']['processId']:
        raise RuntimeError('Verification requires a fresh editor opened on the saved ParkFive copy')
    root=OUTPUT/'reopened'
    root.mkdir()
    baseline=west.OUTPUT/'reopened'
    result={}
    cameras={}
    for scene in ('morning','day'):
        ready(lambda:route.load(editor,scene))
        terrain=ready(lambda:route.snapshot(editor,scene,root/f'{scene}-scene.json'))
        additions=[a for a in terrain['meshes'] if a['label'].startswith(PLANT)]
        terrain['meshes']=[a for a in terrain['meshes'] if not a['label'].startswith(PLANT)]
        if (len(additions)!=5 or terrain!=west.read_json(baseline/f'{scene}-scene.json')
                or ready(lambda:central.read_exposure(editor,root/f'{scene}-volume.json'))!=west.read_json(baseline/f'{scene}-volume.json')):
            raise RuntimeError(f'Existing terrain, water actors, lighting or exposure changed in {scene}')
        planted=runs['inventory'][scene]
        fitted=west.read_json(Path(installed['evidence'])/f'{scene}-trunks.json')
        ready(lambda:check_trunks(editor,'verify',planted,root/f'{scene}-editor-contact.json',fitted))
        cameras[scene]=ready(lambda:camera_plan(editor,planted,root/f'{scene}-cameras.json'))
        with play_current(editor):
            ocean=snapshot_zone(editor,root/f'{scene}-water.json')
            if ocean!=west.read_json(baseline/f'{scene}-runtime.json'):
                raise RuntimeError(f'The saved West600 runtime water changed in {scene}')
            contact=ready(lambda:check_trunks(editor,'verify',planted,root/f'{scene}-pie-contact.json',fitted,True))
            ready(lambda:collision_traces(editor,root/f'{scene}-collision.json',route.probe_plan()))
        rays=route.compare_probes(west.read_json(baseline/f'{scene}-collision.json'),west.read_json(root/f'{scene}-collision.json'))
        result[scene]=dict(collision=rays,pawn_contact=contact)
        print(scene,'both trunks and inherited route confirmed',flush=True)
    guard()
    if west.hashes(TARGET)!=installed['maps']:
        raise RuntimeError('The fresh reopen changed the already saved maps')
    if cameras['day']!=cameras['morning']:
        raise RuntimeError('The day and morning packaged camera ground plans differ')
    west.write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=installed['maps'],verified=result,cameras=cameras))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','install','verify'))
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if args.action=='stage':
        stage()
    else:
        {'install':install,'verify':verify}[args.action](args.port)
