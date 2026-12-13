"""Render unsaved outer-coast terrain plus supported floor in disposable PIE."""
from pathlib import Path
import os
path=Path(__file__).with_name('capture_supported_floor_trial.py')
source=path.read_text(encoding='utf-8')
extra='''
detail="""
import unreal
from pathlib import Path
root=Path(ROOT);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
meshes={}
for stem in ('aoi_10m_outer_cutout','outer_lanikai_1m','outer_lanikai_stitch'):
 path='/Game/GeneratedLocal/NOAA/TrialOuter_'+stem
 if assets.does_asset_exist(path):raise RuntimeError('Trial already exists')
 t=unreal.AssetImportTask();t.filename=str(root/'data/derived/noaa_10335_lanikai_outer_terrain_experiment'/(stem+'.fbx'));t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='TrialOuter_'+stem;t.automated=True;t.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);mesh=assets.load_asset(path)
 if not mesh:raise RuntimeError('Trial import failed '+stem)
 mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE);meshes[stem]=mesh
a=[x for x in actors.get_all_level_actors() if x.get_actor_label()=='SM_AOI_10m_Provisional'];assert len(a)==1
c=a[0].static_mesh_component;mat=c.get_material(0);assert c.set_static_mesh(meshes['aoi_10m_outer_cutout']);c.set_material(0,mat)
for stem in ('outer_lanikai_1m','outer_lanikai_stitch'):
 a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Trial '+stem);c=a.static_mesh_component;c.set_static_mesh(meshes[stem]);c.set_material(0,mat);c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False)
o=next(x for x in actors.get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');b=o.get_water_body_component();b.call_method('FillWaterZoneWithOcean');b.call_method('FillWaterZoneWithOcean')
""".replace('ROOT',repr(str(ROOT)))
execute(detail);time.sleep(5)
'''
source=source.replace('execute(code);time.sleep(5)', 'execute(code);time.sleep(5)\n'+extra)
source=source.replace('-supported-outer','-outerdetail')
if os.environ.get('SANCTUARY_TRACE_OUTER')=='1':
 source=source.replace('TrialOuter_','TrialOuterProbe_').replace('Trial_SupportedExtendedFloor','Trial_SupportedProbeFloor').replace('-outerdetail','-outerprobe')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
