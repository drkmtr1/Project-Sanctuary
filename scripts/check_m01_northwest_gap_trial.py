"""Validate the northwest source closure in the disposable E410 diagnostic project."""

import argparse
import math
import re
import time

import diagnose_m01_northwest_black_shore as diag
from check_m01_pale_carbonate_sand import fixed_camera
from diagnose_m01_e462_pale_strip import hide
from diagnose_m01_west_water_zone import frame,set_wave,snapshot_zone


FOLDER=diag.OUTPUT/'source-closure'
FBX=FOLDER/'source_closure.fbx'
ACTOR='M01 northwest source closure QA'
COARSE='SM_Beach_5m_Cutout'
ready,corner,west=diag.offshore.corner.ready,diag.offshore.corner,diag.saved.west


def actor(editor, remove=False):
    setup=f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(diag.TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
matches=[a for a in actors.get_all_level_actors() if a.get_actor_label()=={ACTOR!r}]
'''
    if remove:
        ready(lambda:editor.python(setup+'''
for item in matches:
    assert actors.destroy_actor(item)
'''))
        return
    if diag.saved.digest(FBX)!=west.read_json(FOLDER/'export.json')['fbx_sha256']:
        raise RuntimeError('The guarded northwest Unreal mesh changed')
    ready(lambda:editor.python(setup+f'''
assert not matches
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
base,=[a for a in actors.get_all_level_actors() if a.get_actor_label()=={COARSE!r}]
folder='/Game/GeneratedLocal/M01NorthwestClosureQA'
path=folder+'/SourceClosure'
mesh=assets.load_asset(path) if assets.does_asset_exist(path) else None
if not mesh:
    task=unreal.AssetImportTask()
    task.filename={str(FBX)!r}
    task.destination_path=folder
    task.destination_name='SourceClosure'
    task.automated=True
    task.save=False
    options=unreal.FbxImportUI()
    options.import_materials=False
    options.import_textures=False
    options.static_mesh_import_data.auto_generate_collision=False
    options.static_mesh_import_data.build_nanite=False
    options.static_mesh_import_data.normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options=options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=assets.load_asset(path)
assert mesh
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
trial=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0.,0.,0.),unreal.Rotator())
trial.set_actor_label({ACTOR!r})
c=trial.static_mesh_component
c.set_static_mesh(mesh)
c.set_material(0,base.static_mesh_component.get_material(0))
c.set_collision_profile_name('BlockAll')
c.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
assert trial.get_actor_enable_collision()
'''))


def local_test(editor,out,scene):
    prefix=f'{scene}-collision'
    route=diag.saved.route.probe_plan()
    points=route+[(e,n) for e in range(-476,-403) for n in range(270,299)]
    for state in (False,True):
        ready(lambda:editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
item,=[a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor) if a.get_actor_label()=={ACTOR!r}]
item.set_actor_enable_collision({state!r})
assert item.get_actor_enable_collision()=={state!r}
'''))
        corner.collision_traces(editor,out/f'{prefix}-{state}.json',points)
    first,second=(west.read_json(out/f'{prefix}-{state}.json')['vertical'] for state in (False,True))
    if (first[:len(route)]!=second[:len(route)] or any(a is not None and a!=b for a,b in zip(first,second))
            or any(a is None and b is not None and b['actor']!=ACTOR for a,b in zip(first,second))):
        raise RuntimeError('The trial changed an existing collision hit')
    added=sum(a is None and b is not None for a,b in zip(first,second))
    if added<100:
        raise RuntimeError(f'Insufficient new intended collision coverage ({added})')
    return dict(route_points=len(route),local_points=len(points)-len(route),new_contacts=added)


def walk(editor,out,scene):
    plan=west.read_json(FOLDER/'crossing-plan.json')
    start,end,normal=plan['start'],plan['end'],plan['normal']
    distance=math.dist(start,end)
    ready(lambda:editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
p.set_actor_enable_collision(True)
p.character_movement.stop_movement_immediately()
xy=unreal.Vector({start[0]*100.!r},{-start[1]*100.!r},500.)
s=unreal.SystemLibrary.line_trace_single(w,xy,unreal.Vector(xy.x,xy.y,0.),unreal.TraceTypeQuery.ECC_VISIBILITY,
    True,[p],unreal.DrawDebugTrace.NONE,True).to_dict()
assert s['blocking_hit'] and s['hit_actor'].get_actor_label()=={COARSE!r},s
half=p.capsule_component.get_scaled_capsule_half_height()
assert p.set_actor_location(s['impact_point']+unreal.Vector(0.,0.,half+5.),False,True)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
'''))
    time.sleep(1.)
    ready(lambda:editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
assert p.character_movement.is_moving_on_ground()
half=p.capsule_component.get_scaled_capsule_half_height()
direction=unreal.Vector({normal[0]!r},{-normal[1]!r},0.)
data=[]
def walk(dt):
    v=p.get_actor_location()
    progress=(v.x/100.-{start[0]!r})*{normal[0]!r}+(-v.y/100.-{start[1]!r})*{normal[1]!r}
    ground=unreal.SystemLibrary.line_trace_single(w,v,unreal.Vector(v.x,v.y,v.z-200.),unreal.TraceTypeQuery.ECC_VISIBILITY,
        True,[p],unreal.DrawDebugTrace.NONE,True).to_dict()
    data.append(dict(e=v.x/100.,n=-v.y/100.,feet=(v.z-half)/100.,progress=progress,
        grounded=p.character_movement.is_moving_on_ground(),actor=ground['hit_actor'].get_actor_label() if ground['blocking_hit'] else None))
    if progress<{distance-.08!r}:
        p.add_movement_input(direction,1.,False)
unreal._m01_nw_walk=(data,unreal.register_slate_post_tick_callback(walk))
'''))
    time.sleep(2.)
    path=out/f'{scene}-seam-walk.json'
    ready(lambda:editor.python(f'''
import json,unreal
data,handle=unreal._m01_nw_walk
unreal.unregister_slate_post_tick_callback(handle)
del unreal._m01_nw_walk
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(data,stream,indent=2)
'''))
    samples=west.read_json(path)
    lateral=max(abs((r['e']-start[0])*normal[1]-(r['n']-start[1])*normal[0]) for r in samples)
    if (samples[0]['actor']!=COARSE or samples[-1]['actor']!=ACTOR or len(samples)<25
            or samples[-1]['progress']<distance-.15 or lateral>.11
            or any(not row['grounded'] or row['feet']<.94 for row in samples)):
        raise RuntimeError(f'Expected a continuous dry crossing; first {samples[0]}, last {samples[-1]}, lateral {lateral:.3f}')
    return dict(samples=len(samples),distance_m=samples[-1]['progress']-samples[0]['progress'],
                min_feet_m=min(r['feet'] for r in samples),maximum_offset_m=lateral)


def views(editor,scene,out):
    prior=west.read_json(diag.saved.OUTPUT/'reopen.json')['results'][scene]['poses']
    pos=out/f'{scene}-off-axis-ground.json'
    corner.collision_traces(editor,pos,[(-429.,262.),(-477.,283.)])
    hits=west.read_json(pos)['vertical']
    if not all(hit and hit['actor']!=ACTOR and hit['xyz'][2]>1.1 and hit['normal_xyz'][2]>.85 for hit in hits):
        raise RuntimeError(f'Expected dry off-axis views on original collision: {hits}')
    positions={'reported':prior['black-control']}
    for (key,yaw,pitch),row in zip((('middle',26.,-12.),('west',23.,-13.)),hits):
        e,n,z=row['xyz']
        positions[key]=(e,n,z+.96,yaw,pitch)
    return positions


def trial(port,name):
    saved=diag.guard()
    out=diag.OUTPUT/name
    out.mkdir()
    editor=corner.surf.central.root.reduced.density.motion.Editor(diag.TARGET/'Sanctuary.uproject',port)
    receipts={}
    for scene in diag.SCENES:
        ready(lambda:diag.saved.route.load(editor,scene))
        try:
            actor(editor)
            with corner.play_current(editor):
                water=snapshot_zone(editor,out/f'{scene}-water-before.json')
                contacts=local_test(editor,out,scene)
                crossing=walk(editor,out,scene)
                results={}
                for name,pose in views(editor,scene,out).items():
                    e,n,z,heading,pitch=pose
                    view=(scene,e,n,heading,pitch)
                    fixed_camera(editor,dict(E=e,N=n,feet=z-.96,grid_heading_deg=heading),pitch)
                    site=f'{scene}-{name}'
                    result={}
                    for phase in (diag.PHASES if name=='reported' else (20.,)):
                        with hide(editor,ACTOR):
                            a=frame(editor,out,f'{site}-{int(phase)}-baseline',view,phase)
                        b=frame(editor,out,f'{site}-{int(phase)}-candidate',view,phase)
                        if max(abs(x-y) for x,y in zip(a['snapshot']['camera'],b['snapshot']['camera']))>.004:
                            raise RuntimeError('A paired camera moved')
                        result[str(phase)]=dict(baseline=a,candidate=b)
                    if name=='reported':
                        set_wave(editor,-1.)
                        for mode in ('baseline','candidate'):
                            clip=f'{site}-{mode}'
                            corner.motion.VIEWS[clip]=view
                            if mode=='baseline':
                                with hide(editor,ACTOR):
                                    corner.motion.record(editor,out,clip,9.,6.)
                            else:
                                corner.motion.record(editor,out,clip,9.,6.)
                            row=west.read_json(out/f'{clip}.json')
                            corner.motion.sampled_clip(out/clip,row['frames'])
                    results[site]=result
                    print(site,'paired render test passed',flush=True)
                if water!=snapshot_zone(editor,out/f'{scene}-water-after.json'):
                    raise RuntimeError('The land correction altered the native ocean')
                receipts[scene]=dict(collisions=contacts,crossing=crossing,views=results)
        finally:
            actor(editor,remove=True)
            diag.guard()
    west.write_json(out/'complete.json',dict(editor=editor.identity,maps=saved['maps'],results=receipts))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8021)
    parser.add_argument('--run',default='closure-radeon')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple run label')
    trial(args.port,args.run)
