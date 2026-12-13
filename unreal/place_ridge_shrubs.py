"""Place six illustrative, nonblocking shrubs on sampled dry park terrain."""
import json
from pathlib import Path
import unreal

def place_ridge_shrubs(root):
    root=Path(root)
    placements=json.loads((root/'config/ridge_shrubs.json').read_text())['placements']
    if len(placements)!=6: raise RuntimeError('Expected six placements')
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    aa=actors.get_all_level_actors()
    if any(a.get_actor_label().startswith('Illustrative ridge shrub ') for a in aa): raise RuntimeError('Shrubs already exist')
    terrain=[a for a in aa if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(terrain)!=12: raise RuntimeError('Unexpected terrain')
    meshes=[assets.load_asset('/Game/ThirdPartyLocal/PolyHaven/Searsia/SM_'+s) for s in ('a','b')]
    if not all(meshes): raise RuntimeError('Missing existing shrub assets')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for index,(x,y,scale,yaw) in enumerate(placements):
        hit=unreal.SystemLibrary.line_trace_single(world,unreal.Vector(x,y,10000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[a for a in aa if a not in terrain],unreal.DrawDebugTrace.NONE,True)
        if not hit or hit.to_dict()['location'].z<=131: raise RuntimeError('Missing dry supported ground')
        z=hit.to_dict()['location'].z
        shrub=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=yaw,roll=0))
        shrub.set_actor_label('Illustrative ridge shrub '+str(index+1))
        shrub.static_mesh_component.set_static_mesh(meshes[index%2]); shrub.static_mesh_component.set_collision_profile_name('NoCollision')
        shrub.set_actor_scale3d(unreal.Vector(scale,scale,scale))
        center,extent=shrub.get_actor_bounds(False)
        position=shrub.get_actor_location(); position.z+=z-(center.z-extent.z)-5
        shrub.set_actor_location(position,False,True)
    print('ILLUSTRATIVE_RIDGE_SHRUBS_PLACED')
