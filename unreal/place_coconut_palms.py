"""Place three representative, unsurveyed palms and simple trunk colliders.

Positions are artistic placeholders inside the local beach area, with heights
sampled from NOAA 10335. They are not claims about specific trees.
"""
import unreal


def place_coconut_palms(mesh):
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    existing={a.get_actor_label() for a in actors.get_all_level_actors()}
    if any(label.startswith(('Coconut palm representative','Palm trunk collision')) for label in existing):
        raise RuntimeError('Refusing to duplicate representative palms')
    cylinder=assets.load_asset('/Engine/BasicShapes/Cylinder')
    if not cylinder:raise RuntimeError('Engine cylinder unavailable')
    placements=[(5500,-6000,644,15,1.0),(2000,-4000,310,110,.85),(4000,-8000,540,210,.9)]
    for index,(x,y,z,yaw,scale) in enumerate(placements,1):
        a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z),unreal.Rotator(pitch=0,yaw=yaw,roll=0))
        a.set_actor_label('Coconut palm representative '+str(index));a.static_mesh_component.set_static_mesh(mesh)
        a.set_actor_scale3d(unreal.Vector(scale,scale,scale));a.static_mesh_component.set_collision_profile_name('NoCollision')
        c=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,z+150*scale))
        c.set_actor_label('Palm trunk collision '+str(index));c.static_mesh_component.set_static_mesh(cylinder)
        c.set_actor_scale3d(unreal.Vector(.7*scale,.7*scale,3*scale));c.static_mesh_component.set_visibility(False)
        c.static_mesh_component.set_collision_profile_name('BlockAll')
