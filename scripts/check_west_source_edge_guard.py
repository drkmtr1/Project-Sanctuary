"""Test approaches to an audited temporary west source-edge boundary."""
from pathlib import Path
import ast
import json
import math

root=Path(__file__).resolve().parents[1];folder=root/'data/derived/noaa_west_source_edge_guard_trial'
audit=json.loads((folder/'audit.json').read_text(encoding='utf-8'))
if audit.get('status')!='passed numerical guards' or audit.get('collision_only') is not True or audit.get('temporary_invisible_source_edge_boundary') is not True or audit.get('geometry_generated') is not True:raise RuntimeError('Source-edge boundary failed its numerical guards')
here=Path(__file__);h=here.with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
tree=ast.parse(here.with_name('check_west_wading_jump.py').read_text(encoding='utf-8'))
setup=next(ast.literal_eval(n.value.args[0]) for n in tree.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='execute' and n.value.args and isinstance(n.value.args[0],ast.Constant) and 'Temporary west inland terrain' in str(n.value.args[0].value))
execute(setup)
install='''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);path='/Game/GeneratedLocal/NOAA/Trial_WestSourceEdgeGuard'
if assets.does_asset_exist(path):raise RuntimeError('Refusing overwrite source-edge trial')
t=unreal.AssetImportTask();t.filename=FBX;t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='Trial_WestSourceEdgeGuard';t.automated=True;t.save=False
opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);m=assets.load_asset(path)
if not m:raise RuntimeError('Cannot import source-edge boundary')
m.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west source-edge boundary');c=a.static_mesh_component;c.set_static_mesh(m);c.set_collision_profile_name('BlockAll');c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE);c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN,unreal.CollisionResponseType.ECR_BLOCK);c.set_editor_property('can_character_step_up_on',unreal.CanBeCharacterBase.ECB_NO);a.set_actor_hidden_in_game(True);a.set_actor_enable_collision(True)
'''.replace('FBX',repr((folder/'west_source_edge_guard.fbx').as_posix()))
execute(install);time.sleep(5);execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
out=ROOT/'reports/local/west-source-edge-guard-walk.json';routes={}
try:
 for index,part in enumerate(audit['parts']):
  start=part['approach_start_east_north_m'];edge=part['approach_edge_east_north_m'];x,y=start[0]*100,-start[1]*100
  dx,dy=edge[0]-start[0],-(edge[1]-start[1]);length=math.hypot(dx,dy);dx/=length;dy/=length
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);p.character_movement.set_editor_property('max_walk_speed',900.0)");time.sleep(4)
  execute('''import unreal,time
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._shore_p=unreal.GameplayStatics.get_player_character(w,0);unreal._shore_start=time.monotonic();unreal._shore_frames=[];unreal._jumped=False
def _shore_tick(dt):
 p=unreal._shore_p;q=p.get_actor_location();t=time.monotonic()-unreal._shore_start
 if t<5:
  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()})
  if t>=.4 and not unreal._jumped:p.jump();unreal._jumped=True
  p.add_movement_input(unreal.Vector(DX,DY,0),1,False)
unreal._shore_callback=unreal.register_slate_post_tick_callback(_shore_tick)
'''.replace('DX',str(dx)).replace('DY',str(dy)));time.sleep(5.5)
  execute("import json;unreal.unregister_slate_post_tick_callback(unreal._shore_callback);open("+repr(str(out))+",'w').write(json.dumps(unreal._shore_frames))")
  frames=json.loads(out.read_text());valid=bool(frames) and abs(frames[0]['x']-x)<200 and abs(frames[0]['y']-y)<300
  routes[str(index)]={'valid_spawn':valid,'frames':frames};print(index,'valid',valid,'last',frames[-1] if frames else None,flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 out.write_text(json.dumps({'routes':routes,'limitation':'Synthetic fast jumps at sampled points only; does not prove every edge, portal or physical control.'},indent=2))
