"""Place one illustrative tree and approximate trunk collider on terrain."""
import json
from pathlib import Path
import unreal

def place_island_tree_01(root):
    root=Path(root); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    all_actors=actors.get_all_level_actors()
    if any(a.get_actor_label() in ('Illustrative coastal broadleaf tree','Illustrative coastal broadleaf trunk') for a in all_actors): raise RuntimeError('Tree actors already exist')
    mesh=assets.load_asset('/Game/ThirdPartyLocal/PolyHaven/IslandTree01/SM_IslandTree01'); cylinder=assets.load_asset('/Engine/BasicShapes/Cylinder')
    if not mesh or not cylinder: raise RuntimeError('Missing tree assets')
    p=json.loads((root/'data/derived/park_palms_experiment/placements.json').read_text())['placements'][1]
    x,y=p['x_cm'],p['y_cm']
    terrain=[a for a in all_actors if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(terrain)!=12: raise RuntimeError('Unexpected terrain count')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    hit=unreal.SystemLibrary.line_trace_single(world,unreal.Vector(x,y,10000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[a for a in all_actors if a not in terrain],unreal.DrawDebugTrace.NONE,True)
    if not hit: raise RuntimeError('No supported ground for tree')
    z=hit.to_dict()['location'].z
    if z<=76: raise RuntimeError('Candidate below artistic water level')
    tree=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=p['yaw_deg'],roll=0))
    tree.set_actor_label('Illustrative coastal broadleaf tree'); tree.static_mesh_component.set_static_mesh(mesh); tree.static_mesh_component.set_collision_profile_name('NoCollision')
    loc=tree.get_actor_location(); center,extent=tree.get_actor_bounds(False); loc.z+=z-(center.z-extent.z); tree.set_actor_location(loc,False,True)
    trunk=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z+150)); trunk.set_actor_label('Illustrative coastal broadleaf trunk')
    trunk.static_mesh_component.set_static_mesh(cylinder); trunk.set_actor_scale3d(unreal.Vector(.7,.7,3)); trunk.static_mesh_component.set_visibility(False); trunk.static_mesh_component.set_collision_profile_name('BlockAll')
    print('ILLUSTRATIVE_BROADLEAF_PLACED',x,y,z)
