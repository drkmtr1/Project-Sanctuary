"""Walk a collision-only diagnostic in the guarded disposable project."""
from pathlib import Path
import sys

path=Path(__file__).with_name('check_shared_shore_walk.py')
source=path.read_text(encoding='utf-8')
insertion='''
execute("""import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/Trial_LanikaiRouteCollision'
if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite trial asset')
t=unreal.AssetImportTask();t.filename=FBX;t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_LanikaiRouteCollision';t.automated=True;t.save=False
opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
if not m:raise RuntimeError('Missing collision trial mesh')
m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary Lanikai route collision trial');c=a.static_mesh_component;c.set_static_mesh(m);c.set_hidden_in_game(True);c.set_collision_profile_name('BlockAll')
""".replace('FBX',repr(str(ROOT/'data/derived/noaa_10335_lanikai_route_collision_only_trial/lanikai_route_floor_collision.fbx'))));time.sleep(5)
'''
source=source.replace("execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')",insertion+"\nexecute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')")
source=source.replace("'reports/local/shared-baseline-walk.json' if baseline", "'reports/local/lanikai-collision-trial-walk.json' if baseline")
sys.argv=[str(path),'--all-groups','--baseline','--lanikai-only']
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
