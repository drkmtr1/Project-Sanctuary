"""Compare the continuous source-supported trial in the disposable candidate."""
from pathlib import Path
path=Path(__file__).with_name('compare_open_shore_strip.py');source=path.read_text(encoding='utf-8')
start=source.index("  execute('''import unreal");end=source.index(";time.sleep(5)",start)
replacement='''  execute("""import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
aa=actors.get_all_level_actors();bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');bedmat=bed.static_mesh_component.get_material(0)
specs=[('Trial_ContinuousCoarse','coast_5m_cutout.fbx','SM_Beach_5m_Cutout'),('Trial_ContinuousFine','coast_1m_inset.fbx','SM_Coast_1m_Provisional'),('Trial_ContinuousRetained','retained_bed.fbx','CUDEM seabed - provisional'),('Trial_ContinuousFloor','continuous_bed.fbx',None)]
for name,filename,label in specs:
 path='/Game/GeneratedLocal/NOAA/'+name
 if assets.does_asset_exist(path):raise RuntimeError('Refusing overwrite '+name)
 t=unreal.AssetImportTask();t.filename=str(Path(ROOT)/'data/derived/noaa_e760_open_shore_continuous_trial_coupled'/filename);t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name=name;t.automated=True;t.save=False
 opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
 if not m:raise RuntimeError('Import failed '+name)
 if name!='Trial_ContinuousRetained':m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
 if label:
  a=next(a for a in aa if a.get_actor_label()==label);c=a.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(m);c.set_material(0,mat)
 else:
  a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary continuous shoreline');c=a.static_mesh_component;c.set_static_mesh(m);c.set_material(0,bedmat);c.set_collision_profile_name('BlockAll')
""".replace('ROOT',repr(str(ROOT))))'''
source=source[:start]+replacement+source[end:]
source=source.replace('e760-strip-','e760-continuous-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
