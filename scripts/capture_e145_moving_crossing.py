"""Compare forced camera crossings of fixed-phase water in disposable PIE.

No gameplay/underwater acceptance is implied; collision is disabled for the camera.
"""
from pathlib import Path
import json,math
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(6)
state=ROOT/'reports/local/e145-moving-waterline-state.json';result={}
for tag in ('baseline','facing'):
 if tag=='facing':execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e145_facing_normals.py'))+')');time.sleep(20)
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 rows=[]
 try:
  execute('''import unreal,time,math
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._cross_p=unreal.GameplayStatics.get_player_character(w,0);unreal._cross_p.set_actor_enable_collision(False);unreal._cross_p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_FLYING);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc);unreal._cross_start=time.monotonic()
def _cross_tick(dt):
 t=time.monotonic()-unreal._cross_start;z=12.5+45.0*math.sin(t*math.pi/4.0);unreal._cross_p.set_actor_location(unreal.Vector(14500,-12000,z),False,True)
unreal._cross_handle=unreal.register_slate_post_tick_callback(_cross_tick)
''');time.sleep(3)
  for i in range(16):
   execute("import json,time;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();c=unreal.GameplayStatics.get_player_camera_manager(w,0).get_camera_location();open("+repr(str(state))+",'w').write(json.dumps({'elapsed_s':round(time.monotonic()-unreal._cross_start,3),'camera_cm':[c.x,c.y,c.z]}))")
   row=json.loads(state.read_text());rows.append(row)
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachMorning.L_BeachMorning'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/e145-crossing-{tag}-{i:02}.png').write_bytes(base64.b64decode(ims[0]['data']));time.sleep(.35)
  print('CAPTURED',tag,len(rows),flush=True)
 finally:
  execute('unreal.unregister_slate_post_tick_callback(unreal._cross_handle)');result[tag]=rows;execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(3)
(ROOT/'reports/local/e145-crossing-comparison.json').write_text(json.dumps({'captures':result,'limitation':'Forced vertical flying, collision disabled, fixed wave phase, discrete frames, not actual gameplay crossing.'},indent=2))
