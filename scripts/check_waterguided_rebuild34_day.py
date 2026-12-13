"""Synthetic 12-second transect walk over the unsaved shallow blend."""
from pathlib import Path
import threading
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck34'))
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
out=ROOT/'.local/shallow-walk-state.json';samples=[];errors=[]
h2,_=send({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'Sanctuary-shallow-walk','version':'1'}}});session2=h2['Mcp-Session-Id']
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0))");time.sleep(2)
 def hold():
  try: send({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'call_tool','arguments':{'toolset_name':'InputToolset.InputToolset','tool_name':'ApplyInput','arguments':{'request':{'entries':[{'key':{'keyName':'W'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':12}}}}},session2)
  except Exception as e: errors.append(str(e))
 worker=threading.Thread(target=hold);worker.start()
 for i in range(12):
  time.sleep(1);execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(out))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");samples.append(json.loads(out.read_text()))
 worker.join();print(json.dumps({'samples':samples,'errors':errors},indent=2));(ROOT/'reports/local/shallow-waterguided-rebuild34-day-walk.json').write_text(json.dumps({'samples':samples,'errors':errors,'limitation':'One synthetic sampled transect, not full-coast or continuous grounding proof'},indent=2))
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
