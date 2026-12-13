"""Render unsaved north seam floor together with the outer-coast trial."""
from pathlib import Path
import os
path=Path(__file__).with_name('capture_lanikai_outer_detail_trial.py')
source=path.read_text(encoding='utf-8')
source=source.replace('TrialOuter_', 'TrialOuterSeam_').replace('-outerdetail','-northseam')
source=source.replace("source=source.replace('-supported-outer','-northseam')", "source=source.replace('-supported-outer','-northseam').replace('Trial_SupportedExtendedFloor','Trial_SupportedSeamFloor')")
source=source.replace("source=path.read_text(encoding='utf-8')", "source=path.read_text(encoding='utf-8').replace('noaa_10335_lanikai_shallow_floor_supported_extension_experiment/lanikai_shallow_floor.fbx','noaa_10335_lanikai_north_seam_floor_experiment/lanikai_supported_floor_adjusted.fbx')")
extra='''
seam="""
import unreal
from pathlib import Path
root=Path(ROOT);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/Trial_NorthSeamFloor'
if assets.does_asset_exist(path):raise RuntimeError('Trial asset already exists')
t=unreal.AssetImportTask();t.filename=str(root/'data/derived/noaa_10335_lanikai_north_seam_floor_experiment/lanikai_north_seam_floor.fbx');t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_NorthSeamFloor';t.automated=True;t.save=False
opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);mesh=assets.load_asset(path)
if not mesh:raise RuntimeError('Seam import failed')
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Trial north seam floor');c=a.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx'));c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False)
""".replace('ROOT',repr(str(ROOT)))
execute(seam);time.sleep(5)
'''
source=source.replace('execute(detail);time.sleep(5)', 'execute(detail);time.sleep(5)\n'+extra)
if os.environ.get('SANCTUARY_WALK_SEAM')=='1':
 source=source.replace('TrialOuterSeam_', 'TrialOuterSeamWalk_').replace('Trial_SupportedSeamFloor', 'Trial_SupportedSeamWalkFloor').replace('Trial_NorthSeamFloor','Trial_NorthSeamWalkFloor').replace('-northseam','-northseam-walk')
if os.environ.get('SANCTUARY_MORNING')=='1':
 source=source.replace('TrialOuterSeam_', 'TrialOuterSeamMorning_').replace('Trial_SupportedSeamFloor', 'Trial_SupportedSeamMorningFloor').replace('Trial_NorthSeamFloor','Trial_NorthSeamMorningFloor')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
