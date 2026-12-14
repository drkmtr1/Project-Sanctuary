"""Install the bounded, joined E121 terrain in two backed-up maps."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1];project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
copy=(root/'.local/ProductionCheckE462').resolve();main=(root/'unreal/Sanctuary').resolve()
if project not in (copy,main):raise RuntimeError('Unexpected project')
backup=root/('.local/backups/e121-main-before' if project==main else '.local/backups/e121-copy-before')
if not all((backup/(level+'.umap')).is_file() for level in ('L_BeachPreview','L_BeachMorning')):raise RuntimeError('Backups required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('SM_Shore_1m_Provisional','SM_E121_JoinedShore','shore_1m.fbx','SM_Shore_1m_Provisional'),('Shallow waterguided trial','SM_E121_JoinedFill','shore_gap_waterguided_trial.fbx','SM_ShallowWaterguidedTrial')]
for label,name,filename,expected in items:
 if assets.does_asset_exist('/Game/GeneratedLocal/NOAA/'+name) or not (root/'data/derived/noaa_10335_e121_joined_shallow_trial'/filename).is_file():raise RuntimeError('Existing output or missing source: '+name)
for level in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot load '+level)
 aa=actors.get_all_level_actors()
 for label,name,filename,expected in items:
  found=[a for a in aa if a.get_actor_label()==label]
  if len(found)!=1 or expected not in found[0].static_mesh_component.get_editor_property('static_mesh').get_path_name():raise RuntimeError('Unexpected source mesh: '+label)
 if len([a for a in aa if a.get_actor_label()=='Native ocean - provisional'])!=1:raise RuntimeError('Unexpected ocean count')
meshes={}
for label,name,filename,expected in items:
 task=unreal.AssetImportTask();task.filename=str(root/'data/derived/noaa_10335_e121_joined_shallow_trial'/filename);task.destination_path='/Game/GeneratedLocal/NOAA';task.destination_name=name;task.automated=True;task.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;task.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not mesh:raise RuntimeError('Import failed '+name)
 mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
 if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Asset save failed '+name)
 meshes[name]=mesh
for level in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot reload '+level)
 aa=actors.get_all_level_actors()
 for label,name,filename,expected in items:
  c=next(a for a in aa if a.get_actor_label()==label).static_mesh_component;material=c.get_material(0);c.set_static_mesh(meshes[name]);c.set_material(0,material)
 o=next(a for a in aa if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().call_method('FillWaterZoneWithOcean');o.get_water_body_component().call_method('FillWaterZoneWithOcean')
 if not levels.save_current_level():raise RuntimeError('Map save failed '+level)
 print('E121_JOINED_SAVED',level)
