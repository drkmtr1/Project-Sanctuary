"""Compare the guarded west inland trial in the disposable saved candidate."""
from pathlib import Path
import json

root=Path(__file__).resolve().parents[1]
folder=root/'data/derived/noaa_west_inland_coverage_trial'
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('geometry_generated') is not True:raise RuntimeError('West terrain has not passed its numerical guards')
path=Path(__file__).with_name('compare_open_shore_strip.py');source=path.read_text(encoding='utf-8')
start=source.index("  execute('''import unreal");end=source.index(';time.sleep(5)',start)
replacement='''  execute("""import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);aa=actors.get_all_level_actors()
bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');bedmat=bed.static_mesh_component.get_material(0)
sand=next(a for a in aa if a.get_actor_label()=='SM_Beach_5m_Cutout').static_mesh_component.get_material(0)
for name,filename in [('Trial_WestRetainedBed','retained_bed.fbx'),('Trial_WestInlandTerrain','restored_west_terrain.fbx')]:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Refusing overwrite '+name)
 t=unreal.AssetImportTask();t.filename=str(Path(FOLDER)/filename);t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name=name;t.automated=True;t.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
 if not m:raise RuntimeError('Import failed '+name)
 if name=='Trial_WestRetainedBed':bed.static_mesh_component.set_static_mesh(m);bed.static_mesh_component.set_material(0,bedmat)
 else:
  m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west inland terrain');c=a.static_mesh_component;c.set_static_mesh(m);c.set_material(0,sand);c.set_collision_profile_name('BlockAll')
""".replace('FOLDER',repr(str(ROOT/'data/derived/noaa_west_inland_coverage_trial'))))'''
source=source[:start]+replacement+source[end:]
source=source.replace('76000,15500,500','-5500,111000,500').replace('yaw=-90','yaw=90').replace("abs(p['x']-76000)","abs(p['x']+5500)").replace("abs(p['y']-15500)","abs(p['y']-111000)").replace('e760-strip-','west-inland-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
