"""Save the reviewed submerged CUDEM component in a separate E410 project."""

import argparse
import shutil
from unittest.mock import patch

import diagnose_m01_e410_offshore_band as trial
import stage_m01_e410_source_apron as apron
from diagnose_m01_west_water_zone import snapshot_zone


ROOT = apron.ROOT
NAME = 'FallRecoveryTrialM01E410SubmergedBed'
SOURCE = apron.TARGET
TARGET = ROOT/'.local'/NAME
BACKUP = ROOT/'.local/backups/m01-e410-submerged-bed-before'
OUTPUT = apron.route.REPORTS/'m01-e410-submerged-bed-saved'
SOURCE_SHAPE = trial.OUTPUT/'submerged-complete'
ACCEPTED = trial.OUTPUT/'complete-source-radeon'
ASSET = 'Content/GeneratedLocal/M01E410OffshoreQA/SubmergedBedComplete.uasset'
OBJECT = '/Game/GeneratedLocal/M01E410OffshoreQA/SubmergedBedComplete'
SCENES = ('day','morning')
central,route,west,digest,ready = apron.central,apron.route,apron.west,apron.digest,apron.ready


def geometry():
    audit=west.read_json(SOURCE_SHAPE/'audit.json')
    evidence=west.read_json(ACCEPTED/'complete.json')
    if (west.hashes(SOURCE)!=evidence['maps'] or evidence['collision_probes']!=615
            or audit['rim_at_trial_box_m']>1e-5 or audit['minimum_depth_below_wave_trough_m']<.90
            or audit['faces']!=431 or audit['fixed_vertex_count']!=71
            or audit['maximum_pin_change_m']>.10 or audit['max_grade']>.28
            or any(row['intersection'] is None for row in audit['render_triangle_ray_hits'])
            or digest(ROOT/audit['source'])!=audit['source_sha256']
            or set(evidence['results'])!={f'{scene}-{site}' for scene in SCENES
                for site in ('corner','west-limit','east-limit','natural-west')}):
        raise RuntimeError('The exact natural-component geometry and completed no-save trial must agree')
    return {p.name:digest(p) for p in (SOURCE_SHAPE/'audit.json',SOURCE_SHAPE/'submerged_bed.obj',
                                      SOURCE_SHAPE/'submerged_bed.fbx')}


def stage():
    apron.guard()
    evidence = geometry()
    expected = west.read_json(apron.OUTPUT/'reopen.json')['maps']
    if west.hashes(SOURCE)!=expected or any(p.exists() for p in (TARGET,BACKUP,OUTPUT)):
        raise RuntimeError('Use the verified E410 source and fresh clone, backups and receipts')
    files = central.files(SOURCE)
    TARGET.mkdir()
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for path in route.MAPS.values():
        dest=BACKUP/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SOURCE/path,dest)
    if central.files(TARGET)!=files or west.hashes(BACKUP)!=expected:
        raise RuntimeError('A source file or its exact backup differs in the clone')
    OUTPUT.mkdir()
    west.write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        original=expected,files=files,geometry=evidence,game=digest(SOURCE/trial.corner.surf.central.root.reduced.GAME)))


def guard(original=False):
    receipt=west.read_json(OUTPUT/'clone.json')
    files=central.files(TARGET)
    if not original:
        if files.pop(ASSET,None) is None:
            raise RuntimeError('The expected saved submerged asset is missing')
        for scene,path in route.MAPS.items():
            if path.as_posix() not in files:
                raise RuntimeError('A previously saved map is missing')
            files[path.as_posix()]=receipt['original'][scene]
    if (receipt['source']!=str(SOURCE) or receipt['target']!=str(TARGET) or receipt['backup']!=str(BACKUP)
            or geometry()!=receipt['geometry'] or central.files(SOURCE)!=receipt['files'] or files!=receipt['files']
            or west.hashes(BACKUP)!=receipt['original']
            or digest(TARGET/trial.corner.surf.central.root.reduced.GAME)!=receipt['game']):
        raise RuntimeError('A protected file, map backup, or audited mesh changed')
    return receipt


def editor_for(port):
    return trial.corner.surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)


def install(port):
    original=guard(original=True)
    editor=editor_for(port)
    for scene in SCENES:
        ready(lambda:route.load(editor,scene))
        with patch.object(trial,'TARGET',TARGET):
            trial.patch_actor(editor,complete=True)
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
        print(scene,'saved the source-supported render-only component',flush=True)
    guard()
    result=west.hashes(TARGET)
    if any(result[scene]==original['original'][scene] for scene in SCENES):
        raise RuntimeError('Expected the new actor in both saved levels')
    west.write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=result,asset=digest(TARGET/ASSET)))


def saved_component(editor,output):
    ready(lambda:editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
actors=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor)
actor,=[a for a in actors if a.get_actor_label()=={trial.PATCH!r}]
bed,=[a for a in actors if a.get_actor_label()=={trial.BED!r}]
a,b=actor.static_mesh_component,bed.static_mesh_component
asset=a.static_mesh
assert asset.get_path_name().split('.')[0]=={OBJECT!r}
assert a.get_material(0)==b.get_material(0) and b.static_mesh.get_name()=='Trial_E1045PairedBed'
assert a.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION and not actor.get_actor_enable_collision()
assert a.get_editor_property('cast_shadow')==b.get_editor_property('cast_shadow') and a.get_editor_property('visible')
assert actor.get_actor_location().length()<.02
rotation=actor.get_actor_rotation()
scale=actor.get_actor_scale3d()
assert max(abs(rotation.pitch),abs(rotation.yaw),abs(rotation.roll))<.00001
assert max(abs(scale.x-1.),abs(scale.y-1.),abs(scale.z-1.))<.00001
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(asset=asset.get_path_name(),collision=str(a.get_collision_enabled()),
                   actor_enabled=actor.get_actor_enable_collision(),source_bed=b.static_mesh.get_path_name(),
                   material=a.get_material(0).get_path_name()),stream,indent=2)
'''))


def verify(port):
    guard()
    old=west.read_json(OUTPUT/'install.json')
    editor=editor_for(port)
    if (west.hashes(TARGET)!=old['maps'] or digest(TARGET/ASSET)!=old['asset']
            or editor.identity['processId']==old['editor']['processId']):
        raise RuntimeError('Reopen the exact saved clone in a fresh editor')
    output=OUTPUT/'reopened'
    output.mkdir()
    results={}
    points=route.probe_plan()+[(e,n) for e in range(-445,-380,2) for n in range(265,291,2)]
    approved=west.read_json(apron.OUTPUT/'reopen.json')['poses']
    for scene in SCENES:
        ready(lambda:route.load(editor,scene))
        ready(lambda:editor.python(f'import runpy; q=runpy.run_path({str(trial.corner.surf.SCRIPT)!r}); '
            f'q["inspect"](*{[str(TARGET),str(trial.corner.surf.PLAN),route.LEVELS[scene],str(output/f"{scene}-audio.json")]!r})'))
        if (west.read_json(output/f'{scene}-audio.json')!=west.read_json(apron.OUTPUT/'reopened'/f'{scene}-audio.json')
                or central.read_exposure(editor,output/f'{scene}-volume.json')!=west.read_json(apron.OUTPUT/'reopened'/f'{scene}-volume.json')):
            raise RuntimeError('The source exposure or SurfWest audio state changed')
        scene_inventory=ready(lambda:route.snapshot(editor,scene,output/f'{scene}-scene.json'))
        scene_inventory['meshes']=[a for a in scene_inventory['meshes'] if a['label']!=trial.PATCH]
        if scene_inventory!=west.read_json(apron.OUTPUT/'reopened'/f'{scene}-scene.json'):
            raise RuntimeError('Existing mesh or lighting inventory changed')
        with trial.corner.play_current(editor):
            saved_component(editor,output/f'{scene}-component.json')
            if snapshot_zone(editor,output/f'{scene}-water.json')!=west.read_json(apron.OUTPUT/'reopened'/f'{scene}-water.json'):
                raise RuntimeError('Native runtime water changed')
            trace_path=output/f'{scene}-collision.json'
            trial.corner.collision_traces(editor,trace_path,points)
            if any(west.read_json(trace_path)!=west.read_json(ACCEPTED/f'{scene}-{state}-collision.json')
                   for state in ('shown','hidden')):
                raise RuntimeError('Saved collision differs from the traced baseline and reviewed component')
            cameras=trial.extra_pose(editor,scene,output/f'{scene}-cameras.json',True)
            for key in ('east-limit','natural-west'):
                saved_pose=cameras[f'{scene}-{key}']
                reviewed=west.read_json(ACCEPTED/f'{scene}-{key}-20-candidate-pose.json')['anchor']
                if max(abs(a-b) for a,b in zip(saved_pose[1:4],reviewed))>.002:
                    raise RuntimeError('A reviewed corner-control camera moved')
        results[scene]=dict(probes=len(points),poses={'corner':approved[scene]['corner'],
            'natural-west':cameras[f'{scene}-natural-west'][1:], 'black-control':cameras[f'{scene}-east-limit'][1:]})
        print(scene,'reopened with identical terrain collision, water, exposure, surf and existing mesh state',flush=True)
    guard()
    if west.hashes(TARGET)!=old['maps']:
        raise RuntimeError('Reopen verification unexpectedly wrote a map')
    west.write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=old['maps'],results=results))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','install','verify'))
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if args.action=='stage':
        stage()
    else:
        {'install':install,'verify':verify}[args.action](args.port)
