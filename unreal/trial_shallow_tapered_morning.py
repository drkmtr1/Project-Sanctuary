"""Install a saved shallow trial mesh in disposable morning map."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/RebuildCheck32').resolve():raise RuntimeError('Unexpected project')
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);a=actors.get_all_level_actors();old=[x for x in a if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional']
if len(old)!=1 or any(x.get_actor_label()=='Shallow tapered trial' for x in a):raise RuntimeError('Unexpected actors')
mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/SM_ShallowTaperedTrial');sand=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx');assert mesh and sand
old[0].set_actor_hidden_in_game(True);old[0].set_actor_enable_collision(False)
n=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));n.set_actor_label('Shallow tapered trial');c=n.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,sand);c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False);c.set_editor_property('can_ever_affect_navigation',False)
print('DISPOSABLE_MORNING_SHALLOW_CREATED')
