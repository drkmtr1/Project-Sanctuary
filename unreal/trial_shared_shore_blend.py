"""Import the shared-shore regrade temporarily in the disposable editor."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
groups=globals().get('SHARED_GROUPS',('beach',))
specs={
 'beach':('noaa_shared_shore_blend_trial',[('SM_Shore_1m_Provisional','SM_SharedShoreBlendTrial','shore_1m.fbx'),('Shallow waterguided trial','SM_SharedFillBlendTrial','shore_gap_waterguided_trial.fbx')]),
 'coast':('noaa_shared_shore_blend_coast_trial',[('SM_Coast_1m_Provisional','SM_SharedCoastBlendTrial','shore_1m.fbx'),('SM_E462_FarVisible','SM_SharedToeBlendTrial','shore_gap_waterguided_trial.fbx')]),
 'lanikai':('noaa_shared_shore_blend_lanikai_trial',[('SM_Lanikai_1m_Provisional','SM_SharedLanikaiBlendTrial','shore_1m.fbx'),('SM_Lanikai_Corner_Provisional','SM_SharedCornerBlendTrial','shore_gap_waterguided_trial.fbx')]),
}
if any(group not in specs for group in groups):raise RuntimeError('Unexpected group')
items=[(folder,*item) for group in groups for folder,entries in [specs[group]] for item in entries]
for folder,label,name,filename in items:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite trial')
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);c=a.static_mesh_component;material=c.get_material(0)
 task=unreal.AssetImportTask();task.filename=str(root/'data/derived'/folder/filename);task.destination_path='/Game/GeneratedLocal/NOAA';task.destination_name=name;task.automated=True;task.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;task.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);m=assets.load_asset(path)
 if not m:raise RuntimeError('Missing imported mesh '+name)
 m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE);c.set_static_mesh(m);c.set_material(0,material)
o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');body=o.get_water_body_component();body.set_water_material(unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean'));body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
print('SHARED_SHORE_TRIAL_READY')
