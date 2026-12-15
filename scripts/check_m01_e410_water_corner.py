"""Attribute the angular western waterline in a separate SurfWest copy."""

import argparse
import shutil
import time

import capture_m01_waterline_motion as motion
import check_m01_west_shore_audio as surf
from check_m01_pale_carbonate_sand import fixed_camera
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_e462_pale_strip import hide, hide_water
from diagnose_m01_west_water_zone import frame, set_wave, snapshot_zone


ROOT, SOURCE, route, west = surf.ROOT, surf.TARGET, surf.route, surf.west
TARGET = ROOT / '.local/E410CornerQA'
OUTPUT = route.REPORTS / 'm01-e410-water-corner'
central = surf.central.central
ready = surf.READY
POSITION = (-410.134, 265.995, 1.475, 88., -9.)
PIXELS = [(u, v) for v in (.48,.51,.57,.61,.63,.645,.66,.69,.73)
          for u in (.25,.36,.42,.445,.451,.47,.50,.55,.58)]
PROFILE = [(e,n) for e in range(-415,-370) for n in range(262,289)]
PATCH = 'M01 E410 verified NOAA apron'
TRIAL_MESH = OUTPUT / 'source-apron-verified/restored_shore_apron.fbx'


def clone():
    surf.guard()
    verified = west.read_json(surf.OUTPUT / 'reopen.json')
    if (TARGET.parent.resolve() != (ROOT / '.local').resolve() or TARGET.exists() or OUTPUT.exists()
            or west.hashes(SOURCE) != verified['maps']):
        raise RuntimeError('Expected the exact verified SurfWest maps and a fresh diagnostic copy')
    files = central.files(SOURCE)
    TARGET.mkdir()
    OUTPUT.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Config', 'Content', 'Build', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    if central.files(TARGET) != files:
        raise RuntimeError('The diagnostic clone differs from the saved source')
    west.write_json(OUTPUT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET),
                                               maps=verified['maps'], files=files))


def guard():
    r = west.read_json(OUTPUT / 'clone.json')
    if (r['source'] != str(SOURCE) or r['target'] != str(TARGET)
            or any(central.files(p) != r['files'] for p in (SOURCE, TARGET))):
        raise RuntimeError('A protected saved asset changed during the no-save trial')
    return r


def trace(editor, output):
    ready(lambda: editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc=unreal.GameplayStatics.get_player_controller(w,0)
p=unreal.GameplayStatics.get_player_character(w,0)
width,height=pc.get_viewport_size()
def xyz(a):
    return [a.x/100.,-a.y/100.,a.z/100.]
def hitdata(origin,end,ignored,count):
    hits=[]
    for i in range(count):
        ray=unreal.SystemLibrary.line_trace_single(w, origin,end,unreal.TraceTypeQuery.ECC_VISIBILITY,
            True,ignored,unreal.DrawDebugTrace.NONE,True)
        fields=ray.to_dict() if ray else {{}}
        if not fields.get('blocking_hit'):
            break
        actor=fields['hit_actor']
        ignored.append(actor)
        hits.append(dict(label=actor.get_actor_label(),point=xyz(fields['impact_point']),
                         normal=xyz(fields['impact_normal']*100.)))
    return hits
rays=[]
for u,v in {PIXELS!r}:
    origin,direction=pc.deproject_screen_position_to_world(u*width,v*height)
    time=(82.5-origin.z)/direction.z if direction.z<-.0001 else -1
    point=xyz(origin+direction*time) if time>0 else None
    hits=hitdata(origin,origin+direction*24000.,[p],4)
    rays.append(dict(uv=[u,v],water_plane=point,hits=hits))
vertical=[]
for e,n in {PROFILE!r}:
    x,y=e*100.,-n*100.
    hits=hitdata(unreal.Vector(x,y,900.),unreal.Vector(x,y,-1200.),[p],4)
    vertical.append(dict(e=e,n=n,hits=hits))
actors=[]
for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor):
    c=a.static_mesh_component
    origin,extent=a.get_actor_bounds(False)
    if (origin.x+extent.x < -41500. or origin.x-extent.x > -37000.
            or origin.y+extent.y < -28900. or origin.y-extent.y > -26200.):
        continue
    asset=c.static_mesh
    material=c.get_material(0)
    actors.append(dict(label=a.get_actor_label(),asset=asset.get_path_name() if asset else None,
        material=material.get_path_name() if material else None,transform=xyz(a.get_actor_location()),
        visible=c.get_editor_property('visible') and not c.get_editor_property('hidden_in_game'),
        collision=str(c.get_collision_enabled()),bounds=[xyz(origin),xyz(extent)]))
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(rays=rays,vertical=vertical,surfaces=actors,viewport=[width,height]),stream,indent=2)
'''))


def focus(editor, scene):
    east, north, feet, heading, pitch = POSITION
    fixed_camera(editor, dict(E=east,N=north,feet=feet,grid_heading_deg=heading),pitch)
    return scene,east,north,heading,pitch


def diagnose(port, name, surfaces):
    original = guard()
    output = OUTPUT / name
    output.mkdir()
    editor = surf.central.root.reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    result = {}
    for scene in ('day','morning'):
        ready(lambda: route.load(editor, scene))
        with play_current(editor):
            view = focus(editor, scene)
            state = snapshot_zone(editor,output / f'{scene}-water-state.json')
            trace(editor,output / f'{scene}-traces.json')
            shots = {f'baseline-{sample}':frame(editor,output,f'{scene}-baseline-{sample}',view,float(sample))
                     for sample in (7,20,33)}
            with hide_water(editor):
                shots['water-off'] = frame(editor,output,f'{scene}-water-off',view,20.)
            for index, label in enumerate(surfaces):
                with hide(editor, label):
                    shots[f'hide-{index}'] = frame(editor,output,f'{scene}-hide-{index}',view,20.)
            collision_traces(editor, output / f'{scene}-collision.json', route.probe_plan())
            result[scene] = dict(zone=state,shots=shots)
            print(scene,'matched phase/terrain controls complete',flush=True)
    guard()
    west.write_json(output / 'complete.json',dict(editor=editor.identity,maps=original['maps'],
                                                 hidden=surfaces,scenes=result))


def apply(editor):
    if not TRIAL_MESH.is_file():
        raise RuntimeError('The numerically verified source apron FBX is required')
    ready(lambda:editor.python(f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
source,=[a for a in actors.get_all_level_actors() if a.get_actor_label()=="SM_Beach_5m_Cutout"]
assert source.static_mesh_component.static_mesh.get_name()=="Trial_ContinuousCoarse"
assert not any(a.get_actor_label()=={PATCH!r} for a in actors.get_all_level_actors())
folder='/Game/GeneratedLocal/M01E410ApronQA'
mesh=assets.load_asset(folder+'/RestoredShoreApron') if assets.does_asset_exist(folder+'/RestoredShoreApron') else None
if not mesh:
    options=unreal.FbxImportUI()
    options.import_materials=False
    options.import_textures=False
    options.static_mesh_import_data.auto_generate_collision=False
    options.static_mesh_import_data.build_nanite=False
    options.static_mesh_import_data.normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task=unreal.AssetImportTask()
    task.filename={str(TRIAL_MESH)!r}
    task.destination_path=folder
    task.destination_name='RestoredShoreApron'
    task.automated=True
    task.save=False
    task.options=options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=assets.load_asset(folder+'/RestoredShoreApron')
assert mesh
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
copy=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0.,0.,0.),unreal.Rotator())
copy.set_actor_label({PATCH!r})
component=copy.static_mesh_component
component.set_static_mesh(mesh)
component.set_material(0,source.static_mesh_component.get_material(0))
component.set_collision_profile_name('BlockAll')
component.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
assert copy.get_actor_enable_collision()
'''))


def remove(editor):
    ready(lambda:editor.python(f'''
import unreal
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors=[a for a in sub.get_all_level_actors() if a.get_actor_label()=={PATCH!r}]
for actor in actors:
    assert sub.destroy_actor(actor)
'''))


def settle(editor, output):
    ready(lambda:editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
x,y=-402.4*100.,-267.39*100.
start=unreal.Vector(x,y,500.)
ray=unreal.SystemLibrary.line_trace_single(w,start,unreal.Vector(x,y,0.),unreal.TraceTypeQuery.ECC_VISIBILITY,
    True,[p],unreal.DrawDebugTrace.NONE,True).to_dict()
assert ray['blocking_hit'] and ray['hit_actor'].get_actor_label()=={PATCH!r}
assert ray['impact_point'].z>85 and ray['impact_normal'].z>.93
p.set_actor_enable_collision(True)
p.character_movement.stop_movement_immediately()
half=p.capsule_component.get_scaled_capsule_half_height()
assert p.set_actor_location(ray['impact_point']+unreal.Vector(0.,0.,half+7.),False,True)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
'''))
    time.sleep(2.)
    ready(lambda:editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
pos=p.get_actor_location()
feet=pos.z-p.capsule_component.get_scaled_capsule_half_height()
assert p.character_movement.is_moving_on_ground() and 85.<feet<150.,(pos,feet)
with open({str(output)!r},'x',encoding='utf-8') as f:
    json.dump(dict(grounded=True,actor_position_cm=[pos.x,pos.y,pos.z],feet_cm=feet),f,indent=2)
'''))


def trial(port,name):
    original=guard()
    output=OUTPUT/name
    output.mkdir()
    editor=surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)
    results={}
    for scene in ('day','morning'):
        for mode in ('baseline','apron'):
            ready(lambda:route.load(editor,scene))
            if mode=='apron':
                apply(editor)
            try:
                with play_current(editor):
                    identifier=f'{scene}-{mode}'
                    view=focus(editor,scene)
                    results[identifier]=dict(states=snapshot_zone(editor,output/f'{identifier}-water.json'),
                        stills={str(phase):frame(editor,output,f'{identifier}-{phase:02}',view,float(phase))
                                for phase in (7,20,33)})
                    with hide_water(editor):
                        frame(editor,output,f'{identifier}-water-off',view,20.)
                    local=output/f'{identifier}-local-collision.json'
                    collision_traces(editor,local,PROFILE)
                    collision_traces(editor,output/f'{identifier}-route-collision.json',route.probe_plan())
                    set_wave(editor,-1.)
                    motion.VIEWS[identifier]=view
                    motion.record(editor,output,identifier,9.,6.)
                    if mode=='apron':
                        settle(editor,output/f'{identifier}-native-pawn.json')
            finally:
                if mode=='apron':
                    remove(editor)
        control=[west.read_json(output/f'{scene}-{mode}-route-collision.json') for mode in ('baseline','apron')]
        results[scene]=dict(route=route.compare_probes(*control))
        a,b=[west.read_json(output/f'{scene}-{mode}-local-collision.json')['vertical'] for mode in ('baseline','apron')]
        fixed=[i for i,hit in enumerate(a) if hit]
        if any(a[i]!=b[i] for i in fixed):
            raise RuntimeError('The restore patch changed an original terrain hit')
        fills=[row for i,row in enumerate(b) if not a[i] and row]
        if not fills or not all(row['actor']==PATCH for row in fills):
            raise RuntimeError('The new surveyed apron did not fill the intended local collision gap')
        results[scene].update(local_unchanged=len(fixed),local_recovered=len(fills))
        prior,new=[results[f'{scene}-{mode}'] for mode in ('baseline','apron')]
        if prior['states']!=new['states']:
            raise RuntimeError('Water state changed during the matched geometry comparison')
        for phase, captured in prior['stills'].items():
            a= captured['snapshot']
            b= new['stills'][phase]['snapshot']
            if max(abs(x-y) for x,y in zip(a['camera'],b['camera']))>.001 or a['waves']!=b['waves']:
                raise RuntimeError('The fixed camera or water setup differs at a paired wave phase')
    guard()
    west.write_json(output/'complete.json',dict(maps=original['maps'],results=results))


def crossing(port, name):
    source=guard()
    output=OUTPUT/name
    output.mkdir()
    editor=surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)
    summary={}
    for scene in ('day','morning'):
        ready(lambda:route.load(editor,scene))
        apply(editor)
        try:
            with play_current(editor):
                ready(lambda:editor.python('''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
a=unreal.Vector(-40520.,-26739.,500.)
hit=unreal.SystemLibrary.line_trace_single(w,a,unreal.Vector(a.x,a.y,0.),unreal.TraceTypeQuery.ECC_VISIBILITY,
    True,[p],unreal.DrawDebugTrace.NONE,True).to_dict()
assert hit['blocking_hit'] and hit['hit_actor'].get_actor_label()=='SM_Beach_5m_Cutout'
half=p.capsule_component.get_scaled_capsule_half_height()
p.character_movement.stop_movement_immediately()
assert p.set_actor_location(hit['impact_point']+unreal.Vector(0.,0.,half+4.),False,True)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
'''))
                time.sleep(1.)
                path=output/f'{scene}-frames.json'
                ready(lambda:editor.python('''
import time,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
assert p.character_movement.is_moving_on_ground()
data=[]
start=time.monotonic()
half=p.capsule_component.get_scaled_capsule_half_height()
def walk(dt):
    pos=p.get_actor_location()
    data.append(dict(seconds=time.monotonic()-start,e=pos.x/100.,n=-pos.y/100.,
                     feet=(pos.z-half)/100.,grounded=p.character_movement.is_moving_on_ground()))
    if pos.x < -40170.:
        p.add_movement_input(unreal.Vector(1.,0.,0.),1.,False)
unreal._m01_e410_cross=(data,unreal.register_slate_post_tick_callback(walk))
'''))
                time.sleep(2.)
                ready(lambda:editor.python(f'''
import json,unreal
data,handle=unreal._m01_e410_cross
unreal.unregister_slate_post_tick_callback(handle)
del unreal._m01_e410_cross
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(data,stream,indent=2)
'''))
            samples=west.read_json(path)
            if (len(samples)<25 or not all(row['grounded'] for row in samples)
                    or not samples[0]['e'] < -404.9 < -403.9 < -401.8 < samples[-1]['e']
                    or min(row['feet'] for row in samples)<.85
                    or max(abs(row['n']-267.39) for row in samples)>.016):
                raise RuntimeError('The native pawn did not complete the grounded approach and seam crossing')
            summary[scene]=dict(samples=len(samples),distance_m=samples[-1]['e']-samples[0]['e'],
                                minimum_feet_m=min(row['feet'] for row in samples))
            print(scene,summary[scene],flush=True)
        finally:
            remove(editor)
    guard()
    west.write_json(output/'complete.json',dict(maps=source['maps'],crossings=summary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('clone','diagnose','trial','cross'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--surface',action='append',default=[])
    parser.add_argument('--port',type=int,default=8021)
    args = parser.parse_args()
    if not args.run.replace('-','').isalnum():
        parser.error('Use a fresh simple run label')
    if args.action == 'clone':
        clone()
    elif args.action == 'diagnose':
        diagnose(args.port,args.run,args.surface)
    elif args.action == 'trial':
        trial(args.port,args.run)
    else:
        crossing(args.port,args.run)
