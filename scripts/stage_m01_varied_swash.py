"""Save only the varied ocean materials and assignment in a separate CentralShore clone."""

import argparse
from pathlib import Path
import shutil
import time

import stage_m01_central_shore as central
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_fine_sand_exposure import GAME, ready


ROOT = central.ROOT
SOURCE = central.TARGET
NAME = SOURCE.name+'Varied'
TARGET = SOURCE.with_name(NAME)
BACKUP = SOURCE.parent/'backups/m01-varied-swash-before'
OUTPUT = central.route.REPORTS/'m01-varied-swash-saved'
TRIAL = ROOT/'unreal/trial_m01_varied_swash.py'
PRIOR_REPORT = central.route.REPORTS/'m01-varied-swash-radeon'
DESTINATION = 'Content/GeneratedLocal/M01VariedSwashQA'
MATERIAL_ROOT = '/Game/GeneratedLocal/M01VariedSwashQA'
MATERIAL_NAMES = ('M_ShoreWash','MI_ShoreWashParent','MI_ShoreWash')
TAG = 'Varied'
BASE = '/Game/GeneratedLocal/M01ShoreTransitionQA/MI_ShoreWash_CentralShore.MI_ShoreWash_CentralShore'
OCEAN = f'{MATERIAL_ROOT}/MI_ShoreWash_{TAG}.MI_ShoreWash_{TAG}'
route = central.route
digest = route.qa.digest


def original_state():
    central.guard()
    original = read_json(central.OUTPUT/'reopen.json')
    measurement = read_json(PRIOR_REPORT/'complete.json')
    reviewed = read_json(PRIOR_REPORT/'measured.json')
    binary = read_json(central.OUTPUT/'package-qa-binary.json')['binary']
    if (hashes(SOURCE)!=original['maps'] or central.asset_hashes()!=original['assets']
            or measurement['source_maps']!=original['maps'] or digest(SOURCE/GAME)!=binary):
        raise RuntimeError('The exact reviewed CentralShore source maps, assets and native QA binary are required')
    for scene in ('day','morning'):
        scores = reviewed['fixed'][f'owner-heading-{scene}']['modes']
        if scores['varied']['median_repeat_iou']>=.2 or scores['prior']['median_repeat_iou']<=.8:
            raise RuntimeError('The reviewed reversible foam timing comparison is required')
    if any(report['ranking']['near_black_pixels']['peak'] for report in reviewed['live'].values()):
        raise RuntimeError('The bounded live-view black-pixel guard did not pass in the shader trial')
    return original,binary


def protected(project):
    maps = {p.as_posix() for p in route.MAPS.values()}
    return {path:sha for path,sha in central.files(project).items()
            if path not in maps and not path.startswith(DESTINATION+'/')}


def stage():
    original,binary = original_state()
    local = (ROOT/'.local').resolve()
    if TARGET.parent.resolve()!=local or BACKUP.parent.resolve().parent!=local:
        raise RuntimeError('The isolated clone or map backups would escape the workspace')
    if any(path.exists() for path in (TARGET,BACKUP,OUTPUT)):
        raise FileExistsError('A fresh clone, backup and artifact report are required')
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
    if (central.files(TARGET)!=source or central.files(SOURCE)!=source or hashes(BACKUP)!=original['maps']
            or digest(TARGET/GAME)!=binary):
        raise RuntimeError('A copied map, source asset or game binary differs from CentralShore')
    write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        original_maps=original['maps'],source_files=source,protected_files=protected(SOURCE),binary=binary))


def guard():
    manifest=read_json(OUTPUT/'clone.json')
    original,binary=original_state()
    if (manifest['source']!=str(SOURCE) or manifest['target']!=str(TARGET) or manifest['backup']!=str(BACKUP)
            or manifest['original_maps']!=original['maps'] or hashes(BACKUP)!=original['maps']
            or central.files(SOURCE)!=manifest['source_files'] or protected(TARGET)!=manifest['protected_files']
            or manifest['binary']!=binary or digest(TARGET/GAME)!=binary):
        raise RuntimeError('Protected clone or source files have changed since staging')
    return manifest


def ocean_state(editor, scene, output, operation):
    editor.python(f'''
import json, unreal
from pathlib import Path
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not levels.is_in_play_in_editor()
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert w.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
ocean,=[a for a in actors if isinstance(a,unreal.WaterBodyOcean)]
body=ocean.get_water_body_component()
if {operation=='save'!r}:
    assert body.get_water_material().get_path_name()=={BASE!r}
    ocean.modify()
    body.modify()
    body.set_water_material(unreal._m01_varied_swash)
water=body.get_water_material()
assert water.get_path_name()=={BASE if operation=='before' else OCEAN!r}
wave=ocean.get_editor_property('water_waves')
assert wave
details=[]
for item in wave.get_editor_property('gerstner_waves'):
    v=item.get_editor_property('direction')
    details.append([item.get_editor_property(key) for key in ('amplitude','steepness','wave_length')]+[v.x,v.y])
assert len(details)==4
rows=[]
for actor in actors:
    if not isinstance(actor,unreal.StaticMeshActor):
        continue
    component=actor.static_mesh_component
    for slot in range(component.get_num_materials()):
        material=component.get_material(slot)
        if material:
            rows.append([actor.get_actor_label(), slot, material.get_path_name()])
if {operation=='save'!r}:
    assert levels.save_current_level()
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(water=water.get_path_name(),wave=wave.get_path_name(),wave_settings=details,slots=sorted(rows)),stream,indent=2)
''')
    return read_json(output)


def asset_hashes():
    candidates={p.name:digest(p) for p in (TARGET/DESTINATION).iterdir() if p.is_file()}
    if set(candidates)!={f'{name}_{TAG}.uasset' for name in MATERIAL_NAMES}:
        raise RuntimeError('Exactly three new water material assets are required')
    return candidates


def install(port):
    manifest=guard()
    if hashes(TARGET)!=manifest['original_maps'] or (TARGET/DESTINATION).exists():
        raise RuntimeError('The cloned project must be fresh before installing the material trial')
    editor=central.Editor(TARGET/'Sanctuary.uproject',port)
    ready(lambda: editor.python('import runpy; runpy.run_path('+repr(str(TRIAL))+
        ',init_globals={"RUN_TAG":'+repr(TAG)+', "SAVED_VARIED_SWASH_CLONE":True})'))
    ready(lambda: editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
for name in {MATERIAL_NAMES!r}:
    asset=assets.load_asset({MATERIAL_ROOT!r}+'/'+name+'_{TAG}')
    assert asset and assets.save_loaded_asset(asset,False), name
'''))
    for scene in route.LEVELS:
        ready(lambda: route.load(editor,scene))
        before=ready(lambda:ocean_state(editor,scene,OUTPUT/f'{scene}-before.json','before'))
        after=ready(lambda:ocean_state(editor,scene,OUTPUT/f'{scene}-installed.json','save'))
        if {**before,'water':OCEAN}!=after:
            raise RuntimeError(f'Unexpected wave or static mesh material change in {scene}')
    guard()
    new=hashes(TARGET)
    if any(new[key]==manifest['original_maps'][key] for key in new):
        raise RuntimeError('Both maps must contain the assigned varied water material')
    write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=new,assets=asset_hashes()))


def verify(port):
    guard()
    install_record=read_json(OUTPUT/'install.json')
    if asset_hashes()!=install_record['assets'] or hashes(TARGET)!=install_record['maps']:
        raise RuntimeError('The saved clone assets have changed since install')
    editor=central.Editor(TARGET/'Sanctuary.uproject',port)
    if editor.identity['processId']==install_record['editor']['processId']:
        raise RuntimeError('Reopen the isolated trial in a new editor before verification')
    output=OUTPUT/f'reopen-{time.time_ns()}'
    output.mkdir()
    old=Path(read_json(central.OUTPUT/'reopen.json')['evidence'])
    collision={}
    for scene in ('morning','day'):
        ready(lambda: route.load(editor,scene))
        new=ocean_state(editor,scene,output/f'{scene}-material.json','verify')
        if new!=read_json(OUTPUT/f'{scene}-installed.json'):
            raise RuntimeError(f'The ocean material or expected wave settings failed serialization in {scene}')
        if (route.snapshot(editor,scene,output/f'{scene}-scene.json')!=read_json(old/f'{scene}-scene.json')
                or central.read_exposure(editor,output/f'{scene}-volume.json')!=read_json(old/f'{scene}-volume.json')):
            raise RuntimeError(f'Existing scene geometry, lighting or exposure changed in {scene}')
        for attempt in range(6):
            result=route.qa.collision_traces(editor,output/f'{scene}-collision-{attempt:02}.json',route.probe_plan(),[])
            if all(result['vertical']):
                break
            time.sleep(1.5)
        original=next(path for path in sorted(old.glob(f'{scene}-collision-*.json'),reverse=True))
        collision[scene]=route.compare_probes(read_json(original),result)
    guard()
    write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=install_record['maps'],assets=asset_hashes(),
        collision=collision,evidence=str(output)))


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
