"""Save and verify the central-shore materials in a separate FineSandEV020 clone."""

import argparse
from pathlib import Path
import shutil
import time

import check_m01_daylight_route as route
from fall_recovery_trial import Editor
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_fine_sand_exposure import OUTPUT as ORIGINAL, TARGET as SOURCE, ROOT, expect_clone as original_guard, ready


NAME = SOURCE.name + 'CentralShore'
TARGET = SOURCE.with_name(NAME)
OUTPUT = route.REPORTS/'m01-central-shore-saved'
BACKUP = SOURCE.parent/'backups/m01-central-shore-before'
TRIAL = ROOT/'unreal/trial_m01_central_shore_transition.py'
TRIAL_REVIEW = route.REPORTS/'m01-central-shore-transition-radeon1'
GUIDE = ROOT/'data/derived/m01_finesand_central_shore_transition'
ASSETS = 'Content/GeneratedLocal/M01ShoreTransitionQA'
TAG = 'CentralShore'
ASSET_NAMES = ('T_CentralShore','M_ShoreWash','MI_ShoreWashParent','MI_ShoreWash','M_ParkLawn','M_Sand03_Approx')
FOAM_PACKAGE = 'Content/GeneratedLocal/NOAA/T_AmbientCGFoam_Provisional.uasset'


def files(root, protected=False):
    excluded = set(route.MAPS.values())
    paths = [root/'Sanctuary.uproject']
    paths.extend(p for folder in ('Config','Content') for p in (root/folder).rglob('*') if p.is_file())
    return {p.relative_to(root).as_posix(): route.qa.digest(p) for p in sorted(paths)
        if not protected or (p.relative_to(root) not in excluded and not p.relative_to(root).as_posix().startswith(ASSETS+'/'))}


def verify_original():
    original_guard()
    expected = read_json(ORIGINAL/'reopen.json')['maps']
    guide = read_json(GUIDE/'manifest.json')
    if (hashes(SOURCE) != expected or route.qa.digest(GUIDE/'central_shore.png') != guide['sha256']
            or read_json(TRIAL_REVIEW/'complete.json')['guide_sha256'] != guide['sha256']):
        raise RuntimeError('The saved FineSandEV020 or the verified shoreline guide differs')
    provenance = read_json(ROOT/'data/raw/ambientcg_foam001/manifest.json')
    foam = next(file for file in provenance['files'] if file['name']=='Foam001.png')
    scanned_foam = ROOT/'data/raw/ambientcg_foam001'/foam['name']
    if (provenance['license'] != 'CC0 1.0' or route.qa.digest(scanned_foam)!=foam['sha256']
            or not (SOURCE/FOAM_PACKAGE).is_file()):
        raise RuntimeError('The verified locally acquired CC0 foam scan is required')
    return expected


def stage():
    original = verify_original()
    local = (ROOT/'.local').resolve()
    if TARGET.parent.resolve()!=local or BACKUP.parent.resolve().parent!=local:
        raise RuntimeError('The trial or backup is outside its named workspace location')
    if any(path.exists() for path in (OUTPUT,TARGET,BACKUP)):
        raise FileExistsError('Fresh clone, backup and report paths are required')
    before = files(SOURCE)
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
    if files(TARGET)!=before or files(SOURCE)!=before or hashes(BACKUP)!=original:
        raise RuntimeError('Clone or map backups differ from the verified source copy')
    write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        original_maps=original,source_files=before,unchanged=files(SOURCE,True)))


def guard():
    manifest = read_json(OUTPUT/'clone.json')
    if (manifest['target']!=str(TARGET) or manifest['source']!=str(SOURCE) or manifest['backup']!=str(BACKUP)
            or hashes(BACKUP)!=manifest['original_maps'] or verify_original()!=manifest['original_maps']
            or files(SOURCE)!=manifest['source_files'] or files(TARGET,True)!=manifest['unchanged']):
        raise RuntimeError('A protected source or clone asset changed')
    return manifest


def material_state(editor, scene, output, assign=False, original=False):
    editor.python(f'''
import json, unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert not levels.is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
ocean,=[actor for actor in actors if isinstance(actor,unreal.WaterBodyOcean)]
body=ocean.get_water_body_component()
before='/Water/Materials/WaterSurface/Water_Material_Ocean.Water_Material_Ocean'
after='/Game/GeneratedLocal/M01ShoreTransitionQA/MI_ShoreWash_{TAG}'
targets={{name: '/Game/GeneratedLocal/M01ShoreTransitionQA/'+name+'_{TAG}' for name in ('M_ParkLawn','M_Sand03_Approx')}}
if {assign!r}:
    assert body.get_water_material().get_path_name()==before
    ocean.modify()
    body.modify()
    body.set_water_material(assets.load_asset(after))
rows=[]
for actor in actors:
    if not isinstance(actor,unreal.StaticMeshActor):
        continue
    component=actor.static_mesh_component
    for index in range(component.get_num_materials()):
        material=component.get_material(index)
        if material is None:
            continue
        name=material.get_name().removesuffix('_{TAG}')
        target=targets.get(name)
        if not target:
            continue
        if {assign!r}:
            assert material.get_name()==name
            actor.modify()
            component.modify()
            component.set_material(index,assets.load_asset(target))
        path=component.get_material(index).get_path_name()
        assert path.split('.')[0]==('/Game/GeneratedLocal/Materials/'+name if {original!r} else target)
        rows.append([actor.get_actor_label(),index,path])
assert len(rows)==21, len(rows)
water=body.get_water_material().get_path_name()
assert water==before if {original!r} else water.split('.')[0]==after
wave_source=ocean.get_editor_property('water_waves')
assert wave_source
if {assign!r}:
    assert levels.save_current_level()
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(water=water,wave_asset=wave_source.get_path_name(),slots=sorted(rows)),stream,indent=2)
''')
    return read_json(output)


def saved_assets(editor):
    editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
for name in {ASSET_NAMES!r}:
    asset=assets.load_asset('/Game/GeneratedLocal/M01ShoreTransitionQA/'+name+'_{TAG}')
    assert asset and assets.save_loaded_asset(asset,False), name
''')


def read_exposure(editor, output):
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actor, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.PostProcessVolume)
settings=actor.get_editor_property('settings')
empty=unreal.PostProcessSettings()
flags=[key for key in dir(empty) if key.startswith('override_')
       and settings.get_editor_property(key)!=empty.get_editor_property(key)]
assert actor.get_editor_property('enabled')
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.DefaultFeature.AutoExposure.Bias')-1.)<.001
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(actor=actor.get_actor_label(),unbound=actor.get_editor_property('unbound'),
        blend_weight=actor.get_editor_property('blend_weight'),priority=actor.get_editor_property('priority'),
        world=w.get_path_name(),override_flags=flags,exposure_bias=settings.get_editor_property('auto_exposure_bias')),
        stream,indent=2)
''')
    return read_json(output)


def asset_hashes():
    expected = {f'{name}_{TAG}.uasset' for name in ASSET_NAMES}
    actual = {p.name:route.qa.digest(p) for p in (TARGET/ASSETS).iterdir() if p.is_file()}
    if set(actual)!=expected:
        raise RuntimeError('The isolated save did not emit exactly six shoreline assets')
    return actual


def install(port):
    manifest = guard()
    if hashes(TARGET)!=manifest['original_maps'] or (TARGET/ASSETS).exists():
        raise RuntimeError('Install requires a fresh untouched clone')
    editor = Editor(TARGET/'Sanctuary.uproject',port)
    ready(lambda: editor.python('import runpy; runpy.run_path('+repr(str(TRIAL))+
        ', init_globals={"RUN_TAG":'+repr(TAG)+', "SAVED_SHORELINE_CLONE":True})'))
    ready(lambda: saved_assets(editor))
    for scene in route.MAPS:
        ready(lambda: route.load(editor,scene))
        before = ready(lambda: material_state(editor,scene,OUTPUT/f'{scene}-material-before.json',original=True))
        after = ready(lambda: material_state(editor,scene,OUTPUT/f'{scene}-material-after.json',assign=True))
        if before['wave_asset']!=after['wave_asset'] or [x[:2] for x in before['slots']]!=[x[:2] for x in after['slots']]:
            raise RuntimeError(f'Unexpected water-wave or terrain slot change in {scene}')
    new_maps = hashes(TARGET)
    if any(new_maps[key]==manifest['original_maps'][key] for key in new_maps):
        raise RuntimeError('Both clone maps must serialize the assigned materials')
    guard()
    write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=new_maps,assets=asset_hashes()))


def verify(port):
    guard()
    installed = read_json(OUTPUT/'install.json')
    if hashes(TARGET)!=installed['maps'] or asset_hashes()!=installed['assets']:
        raise RuntimeError('Candidate has changed since install')
    editor = Editor(TARGET/'Sanctuary.uproject',port)
    if editor.identity['processId']==installed['editor']['processId']:
        raise RuntimeError('Reopen in a new isolated Unreal Editor process')
    output = OUTPUT/f'reopen-{time.time_ns()}'
    output.mkdir()
    comparison = {}
    for scene in ('morning','day'):
        ready(lambda: route.load(editor,scene))
        if (ready(lambda: material_state(editor,scene,output/f'{scene}-material.json'))
                !=read_json(OUTPUT/f'{scene}-material-after.json')):
            raise RuntimeError(f'Material assignment did not survive reopening {scene}')
        current = ready(lambda: route.snapshot(editor,scene,output/f'{scene}-scene.json'))
        prior = read_json(ORIGINAL/f'{scene}-reopened-00.json')
        if prior!=current:
            raise RuntimeError(f'Saved non-material scene inventory differs in {scene}')
        exposure = ready(lambda: read_exposure(editor,output/f'{scene}-volume.json'))
        if exposure!=read_json(ORIGINAL/f'{scene}-volume-reopened.json'):
            raise RuntimeError(f'Map-wide exposure changed in {scene}')
        for attempt in range(6):
            raw = output/f'{scene}-collision-{attempt:02d}.json'
            hits = route.qa.collision_traces(editor,raw,route.probe_plan(),[])
            if all(hits['vertical']):
                break
            time.sleep(2.)
        expected = read_json(Path(read_json(ORIGINAL/'reopen.json')['collision_file']))
        comparison[scene] = route.compare_probes(expected,hits)
    guard()
    write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=installed['maps'],assets=asset_hashes(),
        collision=comparison,evidence=str(output)))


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
