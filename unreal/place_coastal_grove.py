"""Place three illustrative trees and simple trunk colliders on supported ground."""
import json
from pathlib import Path
import unreal

PLACEMENTS=((1,8,1.5),(2,11,1.3),(1,16,1.5))

def place_coastal_grove(root):
    root=Path(root); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem); aa=sub.get_all_level_actors()
    if any(a.get_actor_label().startswith(('Grove coastal tree ','Grove coastal trunk ')) for a in aa): raise RuntimeError('Grove already exists')
    terrain=[a for a in aa if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(terrain)!=12: raise RuntimeError('Unexpected terrain')
    w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); cylinder=assets.load_asset('/Engine/BasicShapes/Cylinder')
    if not cylinder: raise RuntimeError('Missing collider mesh')
    placements=json.loads((root/'data/derived/park_palms_experiment/placements.json').read_text())['placements']
    for number,index,multiplier in PLACEMENTS:
        p=placements[index]; x,y=p['x_cm'],p['y_cm']; s=p['scale']*multiplier
        hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,10000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[a for a in aa if a not in terrain],unreal.DrawDebugTrace.NONE,True)
        if not hit or hit.to_dict()['location'].z<=81: raise RuntimeError('Candidate lacks dry ground')
        z=hit.to_dict()['location'].z; mesh=assets.load_asset(f'/Game/ThirdPartyLocal/PolyHaven/IslandTree0{number}/SM_IslandTree0{number}')
        if not mesh: raise RuntimeError('Missing coastal tree asset')
        tree=sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=p['yaw_deg'],roll=0)); tree.set_actor_label('Grove coastal tree '+str(index)); tree.static_mesh_component.set_static_mesh(mesh); tree.static_mesh_component.set_collision_profile_name('NoCollision'); tree.set_actor_scale3d(unreal.Vector(s,s,s))
        c,e=tree.get_actor_bounds(False); q=tree.get_actor_location(); q.z+=z-(c.z-e.z)-15; tree.set_actor_location(q,False,True)
        trunk=sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z+150*s)); trunk.set_actor_label('Grove coastal trunk '+str(index)); trunk.static_mesh_component.set_static_mesh(cylinder); trunk.set_actor_scale3d(unreal.Vector(.7*s,.7*s,3*s)); trunk.static_mesh_component.set_visibility(False); trunk.static_mesh_component.set_collision_profile_name('BlockAll')
    print('COASTAL_GROVE_PLACED')
