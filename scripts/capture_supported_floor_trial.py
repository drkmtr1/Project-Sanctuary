"""Compare the supported extension in the unsaved disposable gameplay map."""
from pathlib import Path
import sys
path=Path(__file__).with_name('capture_lanikai_toe_views.py')
source=path.read_text(encoding='utf-8')
source=source.replace("if len(sys.argv) not in (2,3) or sys.argv[1] not in ('baseline','candidate') or (len(sys.argv)==3 and sys.argv[2]!='--outer'):raise SystemExit('Choose baseline or candidate, optionally --outer')", "sys.argv=['capture_lanikai_toe_views.py','candidate','--outer']")
insert='''
code="""
import unreal
from pathlib import Path
root=Path(ROOT); assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/Trial_SupportedExtendedFloor'
if assets.does_asset_exist(path):raise RuntimeError('Trial asset already exists')
t=unreal.AssetImportTask();t.filename=str(root/'data/derived/noaa_10335_lanikai_shallow_floor_supported_extension_experiment/lanikai_shallow_floor.fbx');t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_SupportedExtendedFloor';t.automated=True;t.save=False
options=unreal.FbxImportUI();options.import_materials=False;options.import_textures=False;options.static_mesh_import_data.auto_generate_collision=False;t.options=options;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);mesh=assets.load_asset(path)
if not mesh:raise RuntimeError('Trial import failed')
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=[x for x in actors.get_all_level_actors() if x.get_actor_label()=='Lanikai shallow floor trial'];assert len(a)==1
c=a[0].static_mesh_component;m=c.get_material(0);assert c.set_static_mesh(mesh);c.set_material(0,m)
o=next(x for x in actors.get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');body=o.get_water_body_component();body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
""".replace('ROOT',repr(str(ROOT)))
execute(code);time.sleep(5)
'''
source=source.replace("execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')",insert+"\nexecute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')")
source=source.replace("tag=sys.argv[1];project=", "tag=sys.argv[1];project=")
source=source.replace("-outer\" if outer else", "-supported-outer\" if outer else")
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
