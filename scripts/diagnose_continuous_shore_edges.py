"""Hide one candidate terrain actor at a time to identify visible edges."""
from pathlib import Path
import ast
import json

here=Path(__file__)
h=here.with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
tree=ast.parse(here.with_name('check_continuous_shore_walk.py').read_text(encoding='utf-8'))
setup=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='setup' for t in n.targets))
exec(setup)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
try:
 for point,x,y in [('west',63600,11425),('gap',76000,15500)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20')");time.sleep(5)
  pose=ROOT/'reports/local/continuous-edge-pose.json';execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground()}))")
  p=json.loads(pose.read_text());assert p['grounded'] and abs(p['x']-x)<200 and abs(p['y']-y)<200,f'Invalid pose {p}'
  for tag,label in [('all',None),('coarse','SM_Beach_5m_Cutout'),('fine','SM_Coast_1m_Provisional'),('floor','Temporary continuous shoreline')]:
   if label:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();aa=[a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor) if a.get_actor_label()=="+repr(label)+"];assert len(aa)==1;aa[0].set_actor_hidden_in_game(True)")
   time.sleep(2)
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[a for a in r['result']['content'] if a.get('type')=='image'];assert len(images)==1
   (ROOT/f'reports/local/continuous-edge-{point}-{tag}.png').write_bytes(base64.b64decode(images[0]['data']));print(point,tag,flush=True)
   if label:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();aa=[a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor) if a.get_actor_label()=="+repr(label)+"];assert len(aa)==1;aa[0].set_actor_hidden_in_game(False)")
finally:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
