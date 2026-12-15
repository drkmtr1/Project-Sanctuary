"""Save the verified northwest land component in a separate SubmergedBed derivative."""

import argparse
import shutil
from unittest.mock import patch

import check_m01_northwest_gap_trial as trial
from diagnose_m01_west_water_zone import snapshot_zone
import stage_m01_e410_submerged_bed as parent


ROOT=parent.ROOT
NAME='FallRecoveryTrialM01NorthwestShore'
SOURCE=parent.TARGET
TARGET=ROOT/'.local'/NAME
BACKUP=ROOT/'.local/backups/m01-northwest-shore-before'
OUTPUT=parent.route.REPORTS/'m01-northwest-shore-saved'
ASSET='Content/GeneratedLocal/M01NorthwestClosureQA/SourceClosure.uasset'
OBJECT='/Game/GeneratedLocal/M01NorthwestClosureQA/SourceClosure'
ACCEPTED=trial.diag.OUTPUT/'closure-radeon'
SCENES=parent.SCENES
OUTSIDE=[(-436.,287.),(-449.,292.),(-464.,298.),(-474.5,299.),(-412.,286.)]
central,route,west,digest,ready=parent.central,parent.route,parent.west,parent.digest,parent.ready


def geometry():
    audit=west.read_json(trial.FOLDER/'audit.json')
    export=west.read_json(trial.FOLDER/'export.json')
    proof=west.read_json(ACCEPTED/'complete.json')
    measured=west.read_json(ACCEPTED/'measured.json')['results']
    if (west.hashes(SOURCE)!=proof['maps'] or digest(trial.FBX)!=export['fbx_sha256']
            or export['faces']!=2234 or export['vertices']!=1471 or audit['rendered_ray_hits']!=36
            or audit['overlap_retained_land_m2']>1e-5 or audit['dry_zone_grade_max']>.31
            or audit['open_rim_margin_m']<.01 or audit['unpinned_rim_margin_m']<.0259
            or audit['potentially_exposed_rim_m'] or audit['artistic_wet_rim_trim_max_m']>.028
            or audit['bed_overlap']['submerged']['minimum_vertical_separation_m']<1.) or any(
                proof['results'][s]['collisions']['new_contacts']!=239
                or measured[s]['live']['candidate']['maximum_black'] for s in SCENES):
        raise RuntimeError('The exact natural source component and reviewed render/ground controls must agree')
    for item in audit['source']['tiles']:
        if digest(ROOT/item['path'])!=item['sha256']:
            raise RuntimeError(f'A surveyed raster file differs: {item["path"]}')
    return {p.name:digest(p) for p in (trial.FOLDER/'audit.json',trial.FOLDER/'export.json',trial.FBX,
                                      trial.FOLDER/'crossing-plan.json')}


def stage():
    parent.guard()
    source_geometry=geometry()
    original=west.read_json(parent.OUTPUT/'reopen.json')['maps']
    if any(p.exists() for p in (TARGET,BACKUP,OUTPUT)) or west.hashes(SOURCE)!=original:
        raise RuntimeError('Use the verified SubmergedBed input and fresh workspace-local paths')
    files=central.files(SOURCE)
    TARGET.mkdir()
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    for path in route.MAPS.values():
        copy=BACKUP/path
        copy.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SOURCE/path,copy)
    if central.files(TARGET)!=files or west.hashes(BACKUP)!=original:
        raise RuntimeError('The exact clone or map backup differs')
    OUTPUT.mkdir()
    game=west.read_json(parent.OUTPUT/'package-identity.json')['binary']
    west.write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
                                             original=original,files=files,geometry=source_geometry,game=game))


def guard(original=False):
    receipt=west.read_json(OUTPUT/'clone.json')
    files=central.files(TARGET)
    if not original:
        if files.pop(ASSET,None) is None:
            raise RuntimeError('The verified northwest asset is absent')
        for scene,path in route.MAPS.items():
            if path.as_posix() not in files:
                raise RuntimeError('A previously saved map is absent')
            files[path.as_posix()]=receipt['original'][scene]
    if (receipt['source']!=str(SOURCE) or receipt['target']!=str(TARGET) or receipt['backup']!=str(BACKUP)
            or geometry()!=receipt['geometry'] or central.files(SOURCE)!=receipt['files']
            or west.hashes(BACKUP)!=receipt['original'] or files!=receipt['files']
            or digest(TARGET/trial.corner.surf.central.root.reduced.GAME)!=receipt['game']):
        raise RuntimeError('A protected file, exact backup or validated source receipt changed')
    return receipt


def editor_for(port):
    return trial.corner.surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)


def install(port):
    receipt=guard(original=True)
    editor=editor_for(port)
    for scene in SCENES:
        ready(lambda:route.load(editor,scene))
        with patch.object(trial.diag,'TARGET',TARGET):
            trial.actor(editor)
        ready(lambda:editor.python(f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert not levels.is_in_play_in_editor() and world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
asset=assets.load_asset({OBJECT!r})
assert asset and assets.save_loaded_asset(asset,False)
assert levels.save_current_level()
'''))
        print(scene,'saved one collidable source closure',flush=True)
    guard()
    maps=west.hashes(TARGET)
    if any(maps[s]==receipt['original'][s] for s in SCENES):
        raise RuntimeError('Both maps must persist the closure')
    west.write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=maps,asset=digest(TARGET/ASSET)))


def saved_actor(editor,output):
    ready(lambda:editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
actors=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor)
actor,=[a for a in actors if a.get_actor_label()=={trial.ACTOR!r}]
coarse,=[a for a in actors if a.get_actor_label()=={trial.COARSE!r}]
submerged,=[a for a in actors if a.get_actor_label()=={trial.diag.offshore.PATCH!r}]
c=actor.static_mesh_component
assert c.static_mesh.get_path_name().split('.')[0]=={OBJECT!r}
assert c.get_material(0)==coarse.static_mesh_component.get_material(0)
assert c.get_collision_enabled()==unreal.CollisionEnabled.QUERY_AND_PHYSICS and actor.get_actor_enable_collision()
assert c.static_mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag')==unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
assert submerged.static_mesh_component.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION and not submerged.get_actor_enable_collision()
assert actor.get_actor_location().length()<.02
rotation=actor.get_actor_rotation()
scale=actor.get_actor_scale3d()
assert max(abs(rotation.pitch),abs(rotation.yaw),abs(rotation.roll))<.00001
assert max(abs(scale.x-1.),abs(scale.y-1.),abs(scale.z-1.))<.00001
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(asset=c.static_mesh.get_path_name(),profile=str(c.get_collision_profile_name()),
                   collidable=actor.get_actor_enable_collision(),material=c.get_material(0).get_path_name(),
                   retained_submerged_collision=str(submerged.static_mesh_component.get_collision_enabled())),stream,indent=2)
'''))


def verify(port):
    guard()
    editor=editor_for(port)
    installed=west.read_json(OUTPUT/'install.json')
    if (west.hashes(TARGET)!=installed['maps'] or digest(TARGET/ASSET)!=installed['asset']
            or editor.identity['processId']==installed['editor']['processId']):
        raise RuntimeError('Check the exact saved northwest clone after a fresh reopen')
    output=OUTPUT/'reopened'
    output.mkdir()
    results={}
    baseline=west.read_json(parent.OUTPUT/'reopen.json')['results']
    for scene in SCENES:
        ready(lambda:route.load(editor,scene))
        original=parent.OUTPUT/'reopened'
        ready(lambda:editor.python(f'import runpy; q=runpy.run_path({str(trial.corner.surf.SCRIPT)!r}); '
            f'q["inspect"](*{[str(TARGET),str(trial.corner.surf.PLAN),route.LEVELS[scene],str(output/f"{scene}-audio.json")]!r})'))
        if (west.read_json(output/f'{scene}-audio.json')!=west.read_json(original/f'{scene}-audio.json')
                or central.read_exposure(editor,output/f'{scene}-volume.json')!=west.read_json(original/f'{scene}-volume.json')):
            raise RuntimeError('The existing audio or exposure changed')
        inventory=ready(lambda:route.snapshot(editor,scene,output/f'{scene}-scene.json'))
        inventory['meshes']=[row for row in inventory['meshes'] if row['label']!=trial.ACTOR]
        if inventory!=west.read_json(original/f'{scene}-scene.json'):
            raise RuntimeError('The existing meshes or lighting changed')
        with trial.corner.play_current(editor):
            saved_actor(editor,output/f'{scene}-component.json')
            if snapshot_zone(editor,output/f'{scene}-water.json')!=west.read_json(original/f'{scene}-water.json'):
                raise RuntimeError('Existing water changed in the saved northwest map')
            collision=trial.local_test(editor,output,scene)
            for state in (True,False):
                file=f'{scene}-collision-{state}.json'
                if west.read_json(output/file)!=west.read_json(ACCEPTED/file):
                    raise RuntimeError('Existing or newly supported ground differs from the reviewed trial')
            outer=output/f'{scene}-outside-collision.json'
            trial.corner.collision_traces(editor,outer,OUTSIDE)
            if any(row is not None for row in west.read_json(outer)['vertical']):
                raise RuntimeError('A deliberately unsupported nearby trace became collidable')
            crossing=trial.walk(editor,output,scene)
            poses=trial.views(editor,scene,output)
        poses.update({'inherited-corner':baseline[scene]['poses']['corner'],
                      'inherited-bed-end':baseline[scene]['poses']['natural-west']})
        results[scene]=dict(collisions=collision,crossing=crossing,poses=poses,outer_misses=len(OUTSIDE))
        print(scene,'saved water, prior meshes, corridor, local collision and dry seam crossing verified',flush=True)
    guard()
    if west.hashes(TARGET)!=installed['maps']:
        raise RuntimeError('Reopen verification modified the saved maps')
    west.write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=installed['maps'],results=results))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','install','verify'))
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if args.action=='stage':
        stage()
    else:
        {'install':install,'verify':verify}[args.action](args.port)
