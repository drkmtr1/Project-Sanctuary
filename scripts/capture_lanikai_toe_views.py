"""Capture low-angle coastal views in baseline or candidate disposable maps."""
from pathlib import Path
import os
import threading
import sys
if len(sys.argv) not in (2,3) or sys.argv[1] not in ('baseline','candidate') or (len(sys.argv)==3 and sys.argv[2]!='--outer'):raise SystemExit('Choose baseline or candidate, optionally --outer')
tag=sys.argv[1];project='RebuildCheck34' if tag=='baseline' else 'RebuildCheck36'
outer=len(sys.argv)==3
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9',project))
morning=os.environ.get('SANCTUARY_MORNING')=='1';level='L_BeachMorning' if morning else 'L_BeachPreview'
state=ROOT/f'reports/local/lanikai-toe-{tag}{"-outer" if outer else ""}{"-morning" if morning else ""}-positions.json';rows=[]
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 for x,y in (((129000,57000),(131000,60400),(133000,63400)) if outer else ((118000,38300),(121800,41000),(124500,43200))):
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw=50,roll=0))");time.sleep(5)
  execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))")
  position=json.loads(state.read_text());rows.append(position)
  if abs(position['x']-x)>10 or abs(position['y']-y)>10 or not position['grounded']:raise RuntimeError('Unexpected camera position '+str(position))
  if os.environ.get('SANCTUARY_WALK_SEAM')=='1' and x==133000:
   trace=ROOT/'reports/local/lanikai-north-seam-walk-state.json';samples=[];errors=[]
   h2,_=send({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'Sanctuary-north-seam','version':'1'}}});session2=h2['Mcp-Session-Id']
   execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(133800,64200,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw=0,roll=0))");time.sleep(2)
   def hold():
    try:send({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'call_tool','arguments':{'toolset_name':'InputToolset.InputToolset','tool_name':'ApplyInput','arguments':{'request':{'entries':[{'key':{'keyName':'W'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':4}}}}},session2)
    except Exception as error:errors.append(str(error))
   worker=threading.Thread(target=hold);worker.start()
   for _ in range(8):
    time.sleep(.5);execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(trace))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");samples.append(json.loads(trace.read_text()))
   worker.join();(ROOT/'reports/local/lanikai-north-seam-walk.json').write_text(json.dumps({'samples':samples,'errors':errors,'limitation':'One synthetic 4-second route, sampled twice per second; does not prove continuous collision.'},indent=2));print('SEAM_WALK',samples,errors,flush=True)
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw=50,roll=0))");time.sleep(5)
  if os.environ.get('SANCTUARY_TRACE_OUTER')=='1' and x==133000:
   out=ROOT/'reports/local/lanikai-outer-detail-ray-traces.json'
   code='''
import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);width,height=pc.get_viewport_size();rows=[]
for u,v in ((.49,.42),(.52,.43),(.53,.44),(.54,.44),(.55,.45),(.56,.46),(.58,.46),(.60,.47)):
 start,direction=pc.deproject_screen_position_to_world(width*u,height*v)
 hit=unreal.SystemLibrary.line_trace_single(w,start,start+direction*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);d=hit.to_dict() if hit else None
 q=d['location'] if d and d['blocking_hit'] else None;a=d['hit_actor'] if q else None
 rows.append({'u':u,'v':v,'position_cm':[q.x,q.y,q.z] if q else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'viewport':[width,height],'samples':rows,'limitation':'Approximate screen rays; water is noncolliding and refraction/wave phase can change visible pixels.'},indent=2))
'''.replace('OUT',repr(str(out)))
   execute(code)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image']
  if len(images)!=1:raise RuntimeError('Expected one frame')
  (ROOT/f'reports/local/lanikai-toe-{tag}{"-outer" if outer else ""}{"-morning" if morning else ""}-{x}-{y}.png').write_bytes(base64.b64decode(images[0]['data']))
  print(tag,position,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
state.write_text(json.dumps({'positions':rows,'limitation':'Approximate camera views; not confirmed to match the owner screenshot.'},indent=2))
