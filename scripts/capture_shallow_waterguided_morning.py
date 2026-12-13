"""Capture source-based extension in disposable PIE; no map is saved."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck32'))
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(12)
try:
 for name,x,y,z,yaw,pitch in [('shore',14500,-3900,400,-90,-14),('water',14500,-5500,300,-90,-15)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
  time.sleep(8);r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachMorning.L_BeachMorning'},'maxResolution':1920});ims=[i for i in r['result']['content'] if i.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/shallow-waterguided-v41-morning-{name}.png').write_bytes(base64.b64decode(ims[0]['data']));print('Captured',name,flush=True)
finally: execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
