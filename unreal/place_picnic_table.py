"""Place one unsurveyed picnic table and a simple blocking collider."""
from pathlib import Path
import unreal

def place_picnic_table(root):
    root = Path(root)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    aa = actors.get_all_level_actors()
    if any(a.get_actor_label() in ('Illustrative picnic table', 'Picnic table collision') for a in aa):
        raise RuntimeError('Table already exists')
    terrain = [a for a in aa if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.get_material(0) and a.static_mesh_component.get_material(0).get_path_name().startswith('/Game/GeneratedLocal/Materials/M_ParkLawn.')]
    if len(terrain) != 12:
        raise RuntimeError('Unexpected terrain')
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(25000,12000,10000), unreal.Vector(25000,12000,-1000), unreal.TraceTypeQuery.ECC_VISIBILITY, True, [a for a in aa if a not in terrain], unreal.DrawDebugTrace.NONE, True)
    if not hit:
        raise RuntimeError('Missing table support')
    z = hit.to_dict()['location'].z - 2
    mesh = assets.load_asset('/Game/ThirdPartyLocal/PolyHaven/PicnicTable/SM_PicnicTable')
    cube = assets.load_asset('/Engine/BasicShapes/Cube')
    if not mesh or not cube:
        raise RuntimeError('Missing table or collider mesh')
    table = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(25000,12000,z), unreal.Rotator(pitch=0,yaw=0,roll=0))
    table.set_actor_label('Illustrative picnic table')
    table.static_mesh_component.set_static_mesh(mesh)
    table.static_mesh_component.set_collision_profile_name('NoCollision')
    collider = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(25000,12000,z+37.5))
    collider.set_actor_label('Picnic table collision')
    collider.static_mesh_component.set_static_mesh(cube)
    collider.set_actor_scale3d(unreal.Vector(2.24,3.02,.75))
    collider.static_mesh_component.set_visibility(False)
    collider.static_mesh_component.set_collision_profile_name('BlockAll')
    print('ILLUSTRATIVE_PICNIC_TABLE_PLACED', z)
