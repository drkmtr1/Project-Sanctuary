"""Compare the fine terrain's material and shadows at the E760 dark edge."""
from pathlib import Path
import ast
import json

here=Path(__file__)
h=here.with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
tree=ast.parse(here.with_name('check_continuous_shore_walk.py').read_text(encoding='utf-8'))
setup=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='setup' for t in n.targets));exec(setup)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(76000,15500,500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20')");time.sleep(5)
 pose=ROOT/'reports/local/continuous-material-pose.json';execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground()}))")
 p=json.loads(pose.read_text());assert p['grounded'] and abs(p['x']-76000)<200 and abs(p['y']-15500)<200, f'Invalid pose {p}'
 for tag,action in [('baseline','pass'),('no-shadow','fine.static_mesh_component.set_cast_shadow(False)'),('bed-material','fine.static_mesh_component.set_cast_shadow(True);fine.static_mesh_component.set_material(0,floor.static_mesh_component.get_material(0))')]:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();aa=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor);fine=next(a for a in aa if a.get_actor_label()=='SM_Coast_1m_Provisional');floor=next(a for a in aa if a.get_actor_label()=='Temporary continuous shoreline');"+action);time.sleep(3)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[a for a in r['result']['content'] if a.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/continuous-material-{tag}.png').write_bytes(base64.b64decode(images[0]['data']));print(tag,flush=True)
finally:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
