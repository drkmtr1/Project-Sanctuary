"""Save the reviewed water-zone bounds in a fresh copy of the Varied candidate."""

import argparse
from pathlib import Path
import shutil

from check_m01_west_near_water_trial import BOUNDED, EDITOR_ZONE, collision_traces, play_current
from diagnose_m01_west_water_zone import ORIGINAL_BOUNDS, snapshot_zone
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_fine_sand_exposure import GAME, ready
import stage_m01_varied_swash as varied


ROOT, SOURCE, route, central, digest = varied.ROOT, varied.TARGET, varied.route, varied.central, varied.digest
NAME = 'FallRecoveryTrialM01West600'
TARGET = ROOT/'.local'/NAME
BACKUP = ROOT/'.local/backups/m01-west-zone-before'
OUTPUT = route.REPORTS/'m01-west-zone-saved'
REVIEWED = route.REPORTS/'m01-west-near-water-bounded'
CONTACT = route.REPORTS/'m01-west-near-water-edge-contact'
CHANGE = {'center','extent','world_bounds_m','ocean_extent','ocean_render_center','ocean_render_half_extent'}


def original_state():
    receipt = varied.guard()
    original = read_json(varied.OUTPUT/'reopen.json')
    if (hashes(SOURCE)!=original['maps'] or varied.asset_hashes()!=original['assets']
            or digest(SOURCE/GAME)!=receipt['binary']):
        raise RuntimeError('The saved Varied source no longer matches its verified candidate')
    return original,receipt['binary']


def stage():
    original,binary = original_state()
    reviewed = read_json(REVIEWED/'complete.json')
    contact = read_json(CONTACT/'complete.json')
    if (reviewed['bounds']!=list(BOUNDED) or contact['bounds']!=list(BOUNDED)
            or reviewed['maps']!=original['maps'] or contact['maps']!=original['maps']
            or any(item['trace_count']!=186 for item in reviewed['collision'].values())):
        raise RuntimeError('The audited fixed-view and collision trial must match this source')
    local = (ROOT/'.local').resolve()
    if TARGET.parent.resolve()!=local or BACKUP.parent.resolve().parent!=local:
        raise RuntimeError('The clone or backup path would escape the local workspace')
    if any(path.exists() for path in (TARGET,BACKUP,OUTPUT)):
        raise FileExistsError('A fresh isolated clone, backup and report are required')
    source = central.files(SOURCE)
    OUTPUT.mkdir()
    TARGET.mkdir()
    BACKUP.mkdir(parents=True)
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    for path in route.MAPS.values():
        destination = BACKUP/path
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SOURCE/path,destination)
    if central.files(TARGET)!=source or central.files(SOURCE)!=source or hashes(BACKUP)!=original['maps']:
        raise RuntimeError('The copy or reversible backup differs from the original')
    write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        original_maps=original['maps'],source_files=source,binary=binary))


def guard():
    original,binary = original_state()
    record = read_json(OUTPUT/'clone.json')
    current = central.files(TARGET)
    for scene,path in route.MAPS.items():
        current[path.as_posix()] = record['original_maps'][scene]
    if (record['source']!=str(SOURCE) or record['target']!=str(TARGET) or record['backup']!=str(BACKUP)
            or record['original_maps']!=original['maps'] or hashes(BACKUP)!=original['maps']
            or central.files(SOURCE)!=record['source_files'] or current!=record['source_files']
            or record['binary']!=binary or digest(TARGET/GAME)!=binary):
        raise RuntimeError('A protected project file, archive input or map backup changed')
    return record


def editor_state(editor,scene,path,save=False):
    west,east,south,north = BOUNDED
    editor.python(EDITOR_ZONE+f'''
from pathlib import Path
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not levels.is_in_play_in_editor()
assert w.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
if {save!r}:
    assert settings()['world_bounds_m']=={list(ORIGINAL_BOUNDS)!r}
    for item in (zone,ocean,body,mesh):
        item.modify()
    z=zone.get_actor_location().z
    zone.set_actor_location(unreal.Vector({(west+east)*50.},{-(north+south)*50.},z),False,True)
    zone.set_editor_property('zone_extent',unreal.Vector2D({(east-west)*100.},{(north-south)*100.}))
    body.call_method('FillWaterZoneWithOcean')
    body.call_method('FillWaterZoneWithOcean')
    assert settings()['world_bounds_m']=={list(BOUNDED)!r}
    assert levels.save_current_level()
water=settings()
waves=[]
for item in ocean.get_editor_property('water_waves').get_editor_property('gerstner_waves'):
    vector=item.get_editor_property('direction')
    waves.append([item.get_editor_property(key) for key in ('amplitude','steepness','wave_length')]+[vector.x,vector.y])
materials=[]
for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(actor,unreal.StaticMeshActor):
        component=actor.static_mesh_component
        for slot in range(component.get_num_materials()):
            material=component.get_material(slot)
            if material:
                materials.append([actor.get_actor_label(),slot,material.get_path_name()])
assert len(waves)==4
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(water=water,waves=waves,slots=sorted(materials)),stream,indent=2)
''')
    return read_json(path)


def compare(before,after,bounds):
    for key in ('waves','slots'):
        if before[key]!=after[key]:
            raise RuntimeError(f'The saved maps unexpectedly changed {key}')
    a,b = before['water'],after['water']
    if (b['world_bounds_m']!=list(bounds) or b['extent']!=b['ocean_extent'] or a['center'][2]!=b['center'][2]
            or {k:v for k,v in a.items() if k not in CHANGE}!={k:v for k,v in b.items() if k not in CHANGE}):
        raise RuntimeError('The expected water zone and existing ocean invariants do not match')


def install(port):
    record = guard()
    if hashes(TARGET)!=record['original_maps']:
        raise RuntimeError('Install requires exact unmodified copied maps')
    editor=central.Editor(TARGET/'Sanctuary.uproject',port)
    for scene in route.LEVELS:
        ready(lambda:route.load(editor,scene))
        before=ready(lambda:editor_state(editor,scene,OUTPUT/f'{scene}-before.json'))
        after=ready(lambda:editor_state(editor,scene,OUTPUT/f'{scene}-installed.json',save=True))
        compare(before,after,BOUNDED)
    guard()
    saved=hashes(TARGET)
    if any(sha==record['original_maps'][key] for key,sha in saved.items()):
        raise RuntimeError('Both maps must persist the water zone update')
    write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=saved,bounds=BOUNDED))


def verify(port):
    guard()
    installed=read_json(OUTPUT/'install.json')
    editor=central.Editor(TARGET/'Sanctuary.uproject',port)
    if hashes(TARGET)!=installed['maps'] or editor.identity['processId']==installed['editor']['processId']:
        raise RuntimeError('Reopen the exact saved clone in a fresh editor process')
    output=OUTPUT/'reopened'
    output.mkdir()
    original=Path(read_json(varied.OUTPUT/'reopen.json')['evidence'])
    results={}
    for scene in ('morning','day'):
        ready(lambda:route.load(editor,scene))
        loaded=ready(lambda:editor_state(editor,scene,output/f'{scene}-editor.json'))
        compare(read_json(OUTPUT/f'{scene}-before.json'),loaded,BOUNDED)
        if (ready(lambda:route.snapshot(editor,scene,output/f'{scene}-scene.json'))!=read_json(original/f'{scene}-scene.json')
                or ready(lambda:central.read_exposure(editor,output/f'{scene}-volume.json'))!=read_json(original/f'{scene}-volume.json')):
            raise RuntimeError(f'Existing terrain, sun, sky or exposure differs in {scene}')
        with play_current(editor):
            runtime=snapshot_zone(editor,output/f'{scene}-runtime.json')
            expected=read_json(REVIEWED/f'{scene}-expanded-runtime-zone.json')
            if runtime!=expected:
                raise RuntimeError(f'Saved and reopened native runtime water bounds differ from the trial in {scene}')
            ready(lambda:collision_traces(editor,output/f'{scene}-collision.json',route.probe_plan()))
        comparison=route.compare_probes(read_json(REVIEWED/f'{scene}-baseline-collision.json'),
            read_json(output/f'{scene}-collision.json'))
        results[scene]=dict(collision=comparison,native_runtime=runtime)
    guard()
    if hashes(TARGET)!=installed['maps']:
        raise RuntimeError('The saved maps changed during readback')
    write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=installed['maps'],verified=results))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','install','verify'))
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if args.action=='stage':
        stage()
    else:
        {'install':install,'verify':verify}[args.action](args.port)


if __name__=='__main__':
    main()
