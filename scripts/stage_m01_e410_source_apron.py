"""Save the verified NOAA E410 apron in a separate SurfWest derivative."""

import argparse
import shutil

import check_m01_e410_water_corner as trial
from diagnose_m01_west_water_zone import snapshot_zone


ROOT, SOURCE, route, west, ready = trial.ROOT, trial.SOURCE, trial.route, trial.west, trial.ready
NAME = 'FallRecoveryTrialM01E410Apron'
TARGET = ROOT / '.local' / NAME
BACKUP = ROOT / '.local/backups/m01-e410-apron-before'
OUTPUT = route.REPORTS / 'm01-e410-source-apron-saved'
ASSET = 'Content/GeneratedLocal/M01E410ApronQA/RestoredShoreApron.uasset'
ASSET_OBJECT = '/Game/GeneratedLocal/M01E410ApronQA/RestoredShoreApron'
central = trial.central
digest = trial.surf.digest
REVIEWED = trial.OUTPUT / 'repaired'
ROOT_SCENES = trial.surf.central.root.OUTPUT / 'reopened'
VIEW_INPUTS = {
    'corner':(-410.134,265.995,88.,-9.),
    'west-end':(-410.,266.,38.,-17.),
    'east-end':(-355.,246.,343.,-10.),
}


def stage():
    trial.surf.guard()
    recorded = west.read_json(trial.surf.OUTPUT / 'reopen.json')['maps']
    crossing = west.read_json(trial.OUTPUT / 'pawn-crossing/complete.json')
    paired = west.read_json(REVIEWED/'complete.json')
    shape = west.read_json(trial.TRIAL_MESH.parent/'audit.json')
    overlap = west.read_json(trial.TRIAL_MESH.parent/'planar-overlap.json')
    if (any(west.hashes(SOURCE) != saved for saved in (recorded, crossing['maps'], paired['maps']))
            or any(paired['results'][scene]['local_recovered'] != 137 for scene in ('day','morning'))
            or shape['audit']['potential_exposed_boundary_edges'] or overlap['max_coarse_overlap_m2'] > 0.
            or overlap['exact_min_bed_separation_m'] < .85
            or not trial.TRIAL_MESH.exists()):
        raise RuntimeError('The exact source, motion review, crossing and geometric guards must agree')
    if any(digest(ROOT/path) != sha for path,sha in shape['sources'].items()):
        raise RuntimeError('A terrain input changed after the verified export')
    local = (ROOT/'.local').resolve()
    if (TARGET.parent.resolve() != local or BACKUP.parent.resolve().parent != local
            or any(path.exists() for path in (TARGET,BACKUP,OUTPUT))):
        raise RuntimeError('Use fresh workspace-contained clone, backups and receipts')
    for path in (TARGET,BACKUP,OUTPUT):
        path.mkdir(parents=True)
    files = central.files(SOURCE)
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(SOURCE/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    for path in route.MAPS.values():
        target = BACKUP/path
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(SOURCE/path,target)
    if central.files(TARGET) != files or west.hashes(BACKUP) != recorded:
        raise RuntimeError('The new clone or exact original backup differs')
    west.write_json(OUTPUT/'clone.json',dict(source=str(SOURCE),target=str(TARGET),backup=str(BACKUP),
        original=recorded,files=files,fbx=digest(trial.TRIAL_MESH),game=digest(SOURCE/trial.surf.central.root.reduced.GAME)))


def guard(original=False):
    r = west.read_json(OUTPUT/'clone.json')
    files = central.files(TARGET)
    if not original:
        if files.pop(ASSET,None) is None:
            raise RuntimeError('The verified new apron asset is missing')
        for scene,path in route.MAPS.items():
            if path.as_posix() not in files:
                raise RuntimeError('The verified map is missing')
            files[path.as_posix()] = r['original'][scene]
    if (r['source'] != str(SOURCE) or r['target'] != str(TARGET) or r['backup'] != str(BACKUP)
            or central.files(SOURCE) != r['files'] or files != r['files']
            or west.hashes(BACKUP) != r['original'] or digest(trial.TRIAL_MESH) != r['fbx']
            or digest(TARGET/trial.surf.central.root.reduced.GAME) != r['game']):
        raise RuntimeError('A protected source, mapped backup, or geometry digest changed')
    return r


def bound_editor(port):
    trial.TARGET = TARGET
    return trial.surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)


def install(port):
    record=guard(original=True)
    editor=bound_editor(port)
    for scene in ('day','morning'):
        ready(lambda:route.load(editor,scene))
        trial.apply(editor)
        ready(lambda:editor.python(f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert not levels.is_in_play_in_editor() and world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
asset=assets.load_asset({ASSET_OBJECT!r})
assert asset and assets.save_loaded_asset(asset,False)
assert levels.save_current_level()
'''))
        print(scene,'saved one guarded terrain actor',flush=True)
    guard()
    maps=west.hashes(TARGET)
    if any(maps[key]==value for key,value in record['original'].items()):
        raise RuntimeError('Both maps must have persisted the new actor')
    west.write_json(OUTPUT/'install.json',dict(editor=editor.identity,maps=maps,apron=digest(TARGET/ASSET)))


def saved_actor(editor):
    ready(lambda:editor.python(f'''
import unreal
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
source,=[a for a in sub.get_all_level_actors() if a.get_actor_label()=='SM_Beach_5m_Cutout']
actor,=[a for a in sub.get_all_level_actors() if a.get_actor_label()=={trial.PATCH!r}]
c=actor.static_mesh_component
assert c.static_mesh.get_path_name().split('.')[0]=={ASSET_OBJECT!r}
assert actor.get_actor_location().length()<.02 and actor.get_actor_enable_collision()
assert c.get_material(0)==source.static_mesh_component.get_material(0)
assert c.get_collision_enabled()==unreal.CollisionEnabled.QUERY_AND_PHYSICS
assert c.static_mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag')==unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
'''))


def audio(editor,scene,path):
    ready(lambda:editor.python(f'import runpy; q=runpy.run_path({str(trial.surf.SCRIPT)!r}); '
        f'q["inspect"](*{[str(TARGET),str(trial.surf.PLAN),route.LEVELS[scene],str(path)]!r})'))
    if west.read_json(path) != west.read_json(trial.surf.OUTPUT/f'{scene}-reopen.json'):
        raise RuntimeError('Existing SurfWest attenuation or source controls changed')


def cameras(editor,path):
    ready(lambda:editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
views={{}}
for key,(e,n,heading,pitch) in {VIEW_INPUTS!r}.items():
    top=unreal.Vector(e*100.,-n*100.,1000.)
    ray=unreal.SystemLibrary.line_trace_single(w,top,unreal.Vector(top.x,top.y,0.),unreal.TraceTypeQuery.ECC_VISIBILITY,
        True,[],unreal.DrawDebugTrace.NONE,True).to_dict()
    assert ray['blocking_hit'] and ray['hit_actor'].get_actor_label()=='SM_Beach_5m_Cutout', (key,ray)
    feet=ray['impact_point'].z/100.
    assert 1.22<feet<8. and ray['impact_normal'].z>.86,(key,feet)
    views[key]=[e,n,feet+.96,heading,pitch]
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(views,stream,indent=2)
'''))
    return west.read_json(path)


def verify(port):
    guard()
    editor=bound_editor(port)
    written=west.read_json(OUTPUT/'install.json')
    if (west.hashes(TARGET)!=written['maps'] or digest(TARGET/ASSET)!=written['apron']
            or editor.identity['processId']==written['editor']['processId']):
        raise RuntimeError('Use a fresh editor to reopen the exact saved apron maps and asset')
    output=OUTPUT/'reopened'
    output.mkdir()
    result,poses={},{}
    for scene in ('day','morning'):
        ready(lambda:route.load(editor,scene))
        saved_actor(editor)
        audio(editor,scene,output/f'{scene}-audio.json')
        changed=ready(lambda:route.snapshot(editor,scene,output/f'{scene}-scene.json'))
        changed['meshes']=[a for a in changed['meshes'] if a['label']!=trial.PATCH]
        if changed != west.read_json(ROOT_SCENES/f'{scene}-scene.json'):
            raise RuntimeError('An existing scene mesh or light changed')
        exposure=ready(lambda:central.read_exposure(editor,output/f'{scene}-volume.json'))
        if exposure != west.read_json(ROOT_SCENES/f'{scene}-volume.json'):
            raise RuntimeError('Exposure changed with the new apron')
        poses[scene]=cameras(editor,output/f'{scene}-cameras.json')
        with trial.play_current(editor):
            water=snapshot_zone(editor,output/f'{scene}-water.json')
            if water!=west.read_json(REVIEWED/f'{scene}-baseline-water.json'):
                raise RuntimeError('Native runtime water state changed')
            checks={}
            for name,positions in [('route',route.probe_plan()),('local',trial.PROFILE)]:
                path=output/f'{scene}-{name}-collision.json'
                trial.collision_traces(editor,path,positions)
                data=west.read_json(path)
                if data!=west.read_json(REVIEWED/f'{scene}-apron-{name}-collision.json'):
                    raise RuntimeError(f'Reopened {name} collision differs from the accepted unsaved trial')
                checks[name]=len(data['vertical'])
            trial.settle(editor,output/f'{scene}-pawn.json')
        result[scene]=checks
        print(scene,'saved terrain, surf settings, collision and native ground confirmed',flush=True)
    guard()
    if poses['day'] != poses['morning'] or west.hashes(TARGET)!=written['maps']:
        raise RuntimeError('Saved camera poses disagree or verification modified the saved levels')
    west.write_json(OUTPUT/'reopen.json',dict(editor=editor.identity,maps=written['maps'],checks=result,poses=poses))


def crossing(port):
    r=west.read_json(OUTPUT/'reopen.json')
    guard()
    trial.TARGET=TARGET
    trial.OUTPUT=OUTPUT
    def crossing_guard():
        if west.hashes(TARGET)!=r['maps']:
            raise RuntimeError('Saved maps drifted')
        return r

    trial.guard=crossing_guard
    trial.apply=saved_actor
    trial.remove=lambda _editor:None
    trial.crossing(port,'pawn-crossing')
    guard()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','install','verify','cross'))
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if args.action=='stage':
        stage()
    else:
        dict(install=install,verify=verify,cross=crossing)[args.action](args.port)
