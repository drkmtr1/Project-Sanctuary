"""Install bounded E462 shoreline trial into preview and morning maps.

Back up both map packages before running on the production project. NOAA source
vertical datums are not aligned; this locally graded transition is approximate.
"""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project not in ((root/'unreal/Sanctuary').resolve(),(root/'.local/ProductionCheckE462').resolve()):
    raise RuntimeError('Unexpected project: '+str(project))
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
maps=['/Game/GeneratedLocal/Maps/L_BeachPreview','/Game/GeneratedLocal/Maps/L_BeachMorning']
items={
 'SM_E462_JoinedFloor':('noaa_10335_e462_joined_shore_trial','e462_floor.fbx'),
 'SM_E462_JoinedInset':('noaa_10335_e462_joined_shore_trial','coast_1m_inset.fbx'),
 'SM_E462_JoinedConnector':('noaa_10335_e462_joined_shore_trial','coast_1m_5m_connector.fbx'),
 'SM_E462_RouteShelf':('noaa_10335_e462_route_shelf_experiment','e462_route_shelf.fbx'),
 'SM_E462_FarVisible':('noaa_10335_e462_far_toe_matched_experiment','e462_far_toe_visible.fbx'),
 'SM_E462_FarCollision':('noaa_10335_e462_far_toe_matched_experiment','e462_far_toe_collision.fbx'),
}
for name,(folder,filename) in items.items():
 if assets.does_asset_exist('/Game/GeneratedLocal/NOAA/'+name) or not (root/'data/derived'/folder/filename).is_file():
  raise RuntimeError('Existing asset or missing source: '+name)
for level in maps:
 if not levels.load_level(level):raise RuntimeError('Cannot load '+level)
 labels=[a.get_actor_label() for a in actors.get_all_level_actors()]
 for label in ('SM_Coast_1m_Provisional','SM_Coast_Connector_Provisional','Native ocean - provisional'):
  if labels.count(label)!=1:raise RuntimeError('Unexpected actor count '+label+' in '+level)
 if any(name in labels for name in items):raise RuntimeError('Candidate already exists in '+level)
meshes={}
for name,(folder,filename) in items.items():
 task=unreal.AssetImportTask();task.filename=str(root/'data/derived'/folder/filename);task.destination_path='/Game/GeneratedLocal/NOAA';task.destination_name=name;task.automated=True;task.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;task.options=opt
 unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not mesh:raise RuntimeError('Import failed: '+name)
 mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
 if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Asset save failed: '+name)
 meshes[name]=mesh
for level in maps:
 if not levels.load_level(level):raise RuntimeError('Cannot reload '+level)
 worldactors=actors.get_all_level_actors()
 for label,name in [('SM_Coast_1m_Provisional','SM_E462_JoinedInset'),('SM_Coast_Connector_Provisional','SM_E462_JoinedConnector')]:
  a=next(a for a in worldactors if a.get_actor_label()==label);c=a.static_mesh_component;material=c.get_material(0);c.set_static_mesh(meshes[name]);c.set_material(0,material)
 material=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx')
 if not material:raise RuntimeError('Sand material missing')
 for name in ('SM_E462_JoinedFloor','SM_E462_RouteShelf','SM_E462_FarVisible','SM_E462_FarCollision'):
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label(name);c=a.static_mesh_component;c.set_static_mesh(meshes[name]);c.set_material(0,material);c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False)
  if name=='SM_E462_FarCollision':c.set_visibility(False)
 ocean=next(a for a in worldactors if a.get_actor_label()=='Native ocean - provisional');body=ocean.get_water_body_component();body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
 if not levels.save_current_level():raise RuntimeError('Map save failed: '+level)
 print('E462_JOINED_SAVED',level)
