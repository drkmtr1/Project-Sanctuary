"""Create the experimental, CCAP-guided shallow-floor candidate.

This artistic approximation combines unaligned local MSL and NAVD88 sources;
the dated classification is a render guide, not a surveyed shoreline.
"""
from pathlib import Path
import unreal


def create_shallow_waterguided(root, import_file, mesh=None):
    root=Path(root);project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
    if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'):raise RuntimeError('Unexpected project')
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    rows=actors.get_all_level_actors();gap=[x for x in rows if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional']
    if len(gap)!=1 or any(x.get_actor_label()=='Shallow waterguided trial' for x in rows):raise RuntimeError('Unexpected terrain actors')
    if not (root/'data/derived/noaa_cudem_9428/shore_gap_waterguided_trial.fbx').is_file():raise RuntimeError('Missing candidate FBX')
    if mesh is None:mesh=import_file('data/derived/noaa_cudem_9428/shore_gap_waterguided_trial.fbx','/Game/GeneratedLocal/NOAA','SM_ShallowWaterguidedTrial',mesh=True)
    mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Could not save candidate mesh')
    sand=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx')
    if not sand:raise RuntimeError('Missing sand material')
    gap[0].set_actor_hidden_in_game(True);gap[0].set_actor_enable_collision(False)
    x=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));x.set_actor_label('Shallow waterguided trial');c=x.static_mesh_component
    c.set_editor_property('can_ever_affect_navigation',False);c.set_static_mesh(mesh);c.set_material(0,sand);c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False)
    print('SHALLOW_WATERGUIDED_CREATED')
    return x
