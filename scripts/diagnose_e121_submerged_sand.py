"""Capture the reported E121/E134 offshore terrain and sample visible collision."""
from pathlib import Path
import json,sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
trial='--trial' in sys.argv
saved='--saved' in sys.argv
if trial and saved:raise ValueError('Choose trial or saved')
if saved:execute("actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');assert 'SM_E121_JoinedShore' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name();a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Shallow waterguided trial');assert 'SM_E121_JoinedFill' in a.static_mesh_component.get_editor_property('static_mesh').get_path_name()")
if trial:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e121_joined_shallow.py'))+')');time.sleep(8)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
mode='saved' if saved else 'trial' if trial else 'baseline'
state=ROOT/f'reports/local/e121-sand-{mode}-scan.json'
try:
 for tag,x,y,yaw,pitch in [('e134',13400,-5900,-104,-5),('e121',12100,-7300,17,-25)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(7)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});ims=[i for i in r['result']['content'] if i.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/e121-sand-{mode}-{tag}.png').write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',tag,flush=True)
  if tag=='e121':
   execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);width,height=pc.get_viewport_size();rows=[]
for u in (.2,.3,.4,.5,.6,.7,.8):
 for v in (.2,.25,.3,.35,.4,.45):
  start,d=pc.deproject_screen_position_to_world(width*u,height*v);hit=unreal.SystemLibrary.line_trace_single(w,start,start+d*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);h=hit.to_dict() if hit else None;q=h['location'] if h and h['blocking_hit'] else None;a=h['hit_actor'] if q else None
  if q:rows.append({'u':u,'v':v,'east_m':q.x/100,'north_m':-q.y/100,'height_m':q.z/100,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps(rows,indent=2))
'''.replace('OUT',repr(str(ROOT/f'reports/local/e121-sand-{mode}-view-rays.json'))))
 execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();rows=[]
for x in range(8000,19001,200):
 for y in range(-12000,-3999,200):
  hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,2000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
  h=hit.to_dict() if hit else None;q=h['location'] if h and h['blocking_hit'] else None;a=h['hit_actor'] if q else None
  if q:rows.append({'east_m':x/100,'north_m':-y/100,'height_m':q.z/100,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'samples':rows,'limitation':'Visibility collision traces do not include non-colliding meshes or water; no photographic ground truth.'},indent=2))
'''.replace('OUT',repr(str(state))))
 print('TRACED',len(json.loads(state.read_text())['samples']),flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
