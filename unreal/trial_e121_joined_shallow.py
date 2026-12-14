"""Temporarily replace both adjoining shore meshes in the disposable project."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for label,name,filename in [('SM_Shore_1m_Provisional','SM_E121_JoinedShoreTrial','shore_1m.fbx'),('Shallow waterguided trial','SM_E121_JoinedFillTrial','shore_gap_waterguided_trial.fbx')]:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite trial')
 found=[a for a in actors.get_all_level_actors() if a.get_actor_label()==label]
 if len(found)!=1:raise RuntimeError('Unexpected actor count '+label)
 c=found[0].static_mesh_component;material=c.get_material(0);task=unreal.AssetImportTask();task.filename=str(root/'data/derived/noaa_10335_e121_joined_shallow_trial'/filename);task.destination_path='/Game/GeneratedLocal/NOAA';task.destination_name=name;task.automated=True;task.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;task.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);mesh=assets.load_asset(path)
 if not mesh:raise RuntimeError('Import failed '+name)
 mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE);c.set_static_mesh(mesh);c.set_material(0,material)
o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().call_method('FillWaterZoneWithOcean');o.get_water_body_component().call_method('FillWaterZoneWithOcean')
print('E121_JOINED_SHALLOW_TRIAL_READY')
