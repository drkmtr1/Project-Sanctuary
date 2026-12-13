"""Place two illustrative broadleaf trees and approximate trunk colliders."""
import json
from pathlib import Path
import unreal

def place_extra_coastal_trees(root):
    root=Path(root); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem); all_actors=actors.get_all_level_actors()
    if any(a.get_actor_label().startswith(('Additional coastal tree ','Additional coastal trunk ')) for a in all_actors): raise RuntimeError('Additional trees already exist')
    terrain=[a for a in all_actors if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(terrain)!=12: raise RuntimeError('Unexpected terrain')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); cylinder=assets.load_asset('/Engine/BasicShapes/Cylinder')
    placements=json.loads((root/'data/derived/park_palms_experiment/placements.json').read_text())['placements']
    if not cylinder: raise RuntimeError('Missing cylinder')
    for number,index in ((1,10),(2,13)):
        p=placements[index]; x,y=p['x_cm'],p['y_cm']; mesh=assets.load_asset(f'/Game/ThirdPartyLocal/PolyHaven/IslandTree0{number}/SM_IslandTree0{number}')
        if not mesh: raise RuntimeError('Missing coastal tree mesh')
        hit=unreal.SystemLibrary.line_trace_single(world,unreal.Vector(x,y,10000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[a for a in all_actors if a not in terrain],unreal.DrawDebugTrace.NONE,True)
        if not hit: raise RuntimeError('Missing terrain at candidate')
        z=hit.to_dict()['location'].z
        if z<=81: raise RuntimeError('Candidate below artistic water')
        s=p['scale']; tree=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=p['yaw_deg'],roll=0))
        tree.set_actor_label('Additional coastal tree '+str(number)); tree.static_mesh_component.set_static_mesh(mesh); tree.static_mesh_component.set_collision_profile_name('NoCollision'); tree.set_actor_scale3d(unreal.Vector(s,s,s))
        # Bury the pale flat scan skirt slightly; keep the separate collider at ground level.
        center,extent=tree.get_actor_bounds(False); q=tree.get_actor_location(); q.z+=z-(center.z-extent.z)-15.0; tree.set_actor_location(q,False,True)
        trunk=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z+150*s)); trunk.set_actor_label('Additional coastal trunk '+str(number))
        trunk.static_mesh_component.set_static_mesh(cylinder); trunk.set_actor_scale3d(unreal.Vector(.7*s,.7*s,3*s)); trunk.static_mesh_component.set_visibility(False); trunk.static_mesh_component.set_collision_profile_name('BlockAll')
    print('ADDITIONAL_COASTAL_TREES_PLACED')
