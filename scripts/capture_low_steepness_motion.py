"""Capture live waves in saved disposable maps; not a continuous video."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
rows={}
for level,x,y,yaw,pitch in [('L_BeachPreview',21600,1700,-90,-20),('L_BeachMorning',14500,-3900,-90,-14)]:
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},400),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1',pc)");time.sleep(5)
  start=time.monotonic();stamps=[]
  for i in range(40):
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
   stamps.append(round(time.monotonic()-start,3));(ROOT/f'reports/local/low-steepness-motion-{level}-{i:02}.png').write_bytes(base64.b64decode(ims[0]['data']));time.sleep(.5)
  rows[level]=stamps;print('CAPTURED',level,'frames',len(stamps),'duration',stamps[-1],flush=True)
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
(ROOT/'reports/local/low-steepness-motion.json').write_text(json.dumps({'capture_times_s':rows,'limitation':'Discrete editor captures of stationary views; not full-frame video, physical controls or whole-coast coverage.'},indent=2))
