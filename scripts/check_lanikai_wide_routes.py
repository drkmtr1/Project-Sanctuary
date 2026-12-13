"""Sample three beach-to-water PIE walks on the saved disposable candidate."""
from pathlib import Path
import threading
import sys
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck35'))
ends='--ends' in sys.argv
report=ROOT/('reports/local/lanikai-wide-endroutes.json' if ends else 'reports/local/lanikai-wide-multiroute.json');state=ROOT/'reports/local/lanikai-wide-multiroute-state.json';results=[]
h2,_=send({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'Sanctuary-lanikai-multiroute','version':'1'}}});session2=h2['Mcp-Session-Id']
for level in ('L_BeachPreview','L_BeachMorning'):
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(8)
 try:
  for x,y in (((114500,37000),(125500,44500)) if ends else ((118000,38500),(121800,41300),(123900,42800))):
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0))");time.sleep(2)
   errors=[];samples=[]
   def hold():
    try:send({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'call_tool','arguments':{'toolset_name':'InputToolset.InputToolset','tool_name':'ApplyInput','arguments':{'request':{'entries':[{'key':{'keyName':'W'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':6}}}}},session2)
    except Exception as error:errors.append(str(error))
   worker=threading.Thread(target=hold);worker.start()
   for _ in range(6):
    time.sleep(1);execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");samples.append(json.loads(state.read_text()))
   worker.join();results.append({'map':level,'start':[x,y],'samples':samples,'errors':errors});print(level,x,y,'grounded',sum(s['grounded'] for s in samples),'/',len(samples),flush=True)
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
report.write_text(json.dumps({'routes':results,'limitation':'Six synthetic 6-second routes at selected coordinates; samples do not establish continuous grounding or full shoreline coverage.'},indent=2))
if any(r['errors'] or not all(s['grounded'] for s in r['samples']) or r['samples'][-1]['y']>r['start'][1]-500 for r in results):raise RuntimeError('A route did not remain grounded or move as expected')
