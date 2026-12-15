"""Test audited invisible shallow collision in the disposable west trial."""
from pathlib import Path
import json

root=Path(__file__).resolve().parents[1];folder=root/'data/derived/noaa_west_shallow_collision_trial'
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('collision_only') is not True or audit.get('geometry_generated') is not True:raise RuntimeError('Collision trial failed its numerical guards')
path=Path(__file__).with_name('check_west_inland_coverage.py');source=path.read_text(encoding='utf-8')
play="execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')"
install='''import unreal
from pathlib import Path
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/Trial_WestShallowCollision'
if assets.does_asset_exist(path):raise RuntimeError('Refusing to overwrite collision trial')
t=unreal.AssetImportTask();t.filename=str(Path(FOLDER)/'west_shallow_collision.fbx');t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_WestShallowCollision';t.automated=True;t.save=False
opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
if not m:raise RuntimeError('Cannot import shallow collision')
m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west shallow collision');c=a.static_mesh_component;c.set_static_mesh(m);c.set_collision_profile_name('BlockAll');a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)
'''.replace('FOLDER',repr(str(folder)))
assert play in source
source=source.replace(play,'execute('+repr(install)+');time.sleep(5)\n'+play)
old="[('east-end',-5500,111000,0,1),('middle',-15000,111000,0,1),('west',-40000,111000,0,1),('north-source-edge',-99000,-59000,0,-1)]"
assert old in source
source=source.replace(old,"[('reported',-97000,-61000,0,-1),('shore-to-bed',-97000,-60500,0,-1),('alongshore',-97000,-61000,-1,0)]").replace('west-inland-frame-walk.json','west-shallow-collision-frame-walk.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
