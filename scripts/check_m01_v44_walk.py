"""Sample a continuous three-minute movement-input walk in the main editor map.

Input uses Unreal's player movement component, not physical keyboard events.
The route is approximate and checkpoints do not prove continuous contact.
"""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'","ROOT / 'unreal/Sanctuary/Sanctuary.uproject'"))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
state=ROOT/'reports/local/m01-three-minute-state.json';report=ROOT/'reports/local/m01-v44-three-minute-walk.json';samples=[]
try:
 execute('''import unreal,time,math
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._m01_p=unreal.GameplayStatics.get_player_character(w,0);unreal._m01_start=time.monotonic()
def _m01_tick(dt):
 t=time.monotonic()-unreal._m01_start
 if t>=180:return
 yaw=-143 if t<35 else -165 if t<70 else -175 if t<115 else -167 if t<150 else -165
 angle=math.radians(yaw);unreal._m01_p.add_movement_input(unreal.Vector(math.cos(angle),math.sin(angle),0),1.0,False)
unreal._m01_handle=unreal.register_slate_post_tick_callback(_m01_tick)
''')
 for i in range(18):
  time.sleep(10);execute("import json,time;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();v=p.get_velocity();open("+repr(str(state))+",'w').write(json.dumps({'elapsed_s':round(time.monotonic()-unreal._m01_start,2),'position_cm':[q.x,q.y,q.z],'grounded':p.character_movement.is_moving_on_ground(),'speed_cm_s':(v.x*v.x+v.y*v.y+v.z*v.z)**0.5}))");sample=json.loads(state.read_text());samples.append(sample);print('CHECKPOINT',sample,flush=True)
finally:
 try:execute('unreal.unregister_slate_post_tick_callback(unreal._m01_handle)')
 finally:
  report.write_text(json.dumps({'samples':samples,'limitations':'Automated movement component, one approximate route, 10-second checkpoints; no physical input, continuous-contact or visual acceptance proof.'},indent=2))
  execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
if len(samples)!=18 or any(not s['grounded'] for s in samples):raise RuntimeError('One or more sampled points were not grounded')
if any(s['speed_cm_s']<100 for s in samples if s['elapsed_s']<175):raise RuntimeError('Movement stalled before input finished')
if any(sum((b-a)**2 for a,b in zip(samples[i-1]['position_cm'],samples[i]['position_cm']))**0.5>6000 for i in range(1,len(samples))):raise RuntimeError('Unexpected position discontinuity or reset')
print('THREE_MINUTE_SAMPLES_COMPLETE',report)
