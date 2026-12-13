"""Place six illustrative palms and approximate trunk colliders in the park."""
import json
from pathlib import Path
import unreal


def place_sparse_park_palms(root, mesh):
    root = Path(root)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if any(a.get_actor_label().startswith(('Sparse park palm ', 'Sparse park trunk ')) for a in actors.get_all_level_actors()):
        raise RuntimeError('Refusing duplicate park palms')
    cylinder = assets.load_asset('/Engine/BasicShapes/Cylinder')
    if not mesh or not cylinder:
        raise RuntimeError('Missing palm or trunk collision mesh')
    placements = json.loads((root / 'data/derived/park_palms_experiment/placements.json').read_text())['placements']
    for number in (1,3,4,7,13,15):
        p = placements[number-1]
        x,y,z,s = p['x_cm'],p['y_cm'],p['z_cm'],p['scale']
        palm = actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=p['yaw_deg'],roll=0))
        palm.set_actor_label('Sparse park palm ' + str(number))
        palm.static_mesh_component.set_static_mesh(mesh)
        palm.set_actor_scale3d(unreal.Vector(s,s,s))
        palm.static_mesh_component.set_collision_profile_name('NoCollision')
        trunk = actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z+150*s))
        trunk.set_actor_label('Sparse park trunk ' + str(number))
        trunk.static_mesh_component.set_static_mesh(cylinder)
        trunk.set_actor_scale3d(unreal.Vector(.7*s,.7*s,3*s))
        trunk.static_mesh_component.set_visibility(False)
        trunk.static_mesh_component.set_collision_profile_name('BlockAll')
    return 6
