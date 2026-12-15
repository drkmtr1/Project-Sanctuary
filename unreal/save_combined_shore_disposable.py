"""Save the checked combined shoreline to the backed-up disposable copy only."""
from pathlib import Path
import unreal

root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
backup=root/'.local/backups/combined-trial-before'
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
maps=('L_BeachPreview','L_BeachMorning')
if not all((backup/(name+'.umap')).is_file() for name in maps):raise RuntimeError('Both map backups are required')
items=[('SM_Shore_1m_Provisional','SM_SharedShoreBlendTrial','SM_E121_JoinedShore'),('Shallow waterguided trial','SM_SharedFillBlendTrial','SM_E121_JoinedFill'),('SM_Coast_1m_Provisional','SM_SharedCoastBlendTrial','SM_E462_JoinedInset'),('SM_E462_FarVisible','SM_SharedToeBlendTrial','SM_E462_FarVisible')]
names=[item[1] for item in items]+['Trial_LanikaiRetainedBedCoast','Trial_LanikaiBedReplacementCoast']
meshes={name:assets.load_asset('/Game/GeneratedLocal/NOAA/'+name) for name in names}
if not all(meshes.values()):raise RuntimeError('Required imported candidate assets missing')
for level in maps:
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot load '+level)
 aa=actors.get_all_level_actors()
 for label,name,expected in items:
  matches=[a for a in aa if a.get_actor_label()==label]
  if len(matches)!=1 or expected not in matches[0].static_mesh_component.get_editor_property('static_mesh').get_path_name():raise RuntimeError('Unexpected source '+label)
 if len([a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional'])!=1 or len([a for a in aa if a.get_actor_label()=='Native ocean - provisional'])!=1:raise RuntimeError('Unexpected actor inventory')
 if any(a.get_actor_label()=='Combined shoreline replacement' for a in aa):raise RuntimeError('Replacement already installed')
for name in names:
 if not assets.save_loaded_asset(meshes[name],False):raise RuntimeError('Unable to save '+name)
for level in maps:
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot reload '+level)
 aa=actors.get_all_level_actors()
 for label,name,expected in items:
  c=next(a for a in aa if a.get_actor_label()==label).static_mesh_component;mat=c.get_material(0);c.set_static_mesh(meshes[name]);c.set_material(0,mat)
 bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');mat=bed.static_mesh_component.get_material(0);bed.static_mesh_component.set_static_mesh(meshes['Trial_LanikaiRetainedBedCoast']);bed.static_mesh_component.set_material(0,mat)
 a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Combined shoreline replacement');c=a.static_mesh_component;c.set_static_mesh(meshes['Trial_LanikaiBedReplacementCoast']);c.set_material(0,mat);c.set_collision_profile_name('BlockAll')
 ocean=next(a for a in aa if a.get_actor_label()=='Native ocean - provisional');ocean.get_water_body_component().call_method('FillWaterZoneWithOcean');ocean.get_water_body_component().call_method('FillWaterZoneWithOcean')
 if not levels.save_current_level():raise RuntimeError('Cannot save '+level)
 print('COMBINED_DISPOSABLE_SAVED',level)
