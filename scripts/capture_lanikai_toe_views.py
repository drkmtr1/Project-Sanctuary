"""Capture low-angle coastal views in baseline or candidate disposable maps."""
from pathlib import Path
import sys
if len(sys.argv)!=2 or sys.argv[1] not in ('baseline','candidate'):raise SystemExit('Choose baseline or candidate')
tag=sys.argv[1];project='RebuildCheck34' if tag=='baseline' else 'RebuildCheck36'
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9',project))
state=ROOT/f'reports/local/lanikai-toe-{tag}-positions.json';rows=[]
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 for x,y in ((118000,38300),(121800,41000),(124500,43200)):
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw=50,roll=0))");time.sleep(5)
  execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))")
  position=json.loads(state.read_text());rows.append(position)
  if abs(position['x']-x)>10 or abs(position['y']-y)>10 or not position['grounded']:raise RuntimeError('Unexpected camera position '+str(position))
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image']
  if len(images)!=1:raise RuntimeError('Expected one frame')
  (ROOT/f'reports/local/lanikai-toe-{tag}-{x}-{y}.png').write_bytes(base64.b64decode(images[0]['data']))
  print(tag,position,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
state.write_text(json.dumps({'positions':rows,'limitation':'Approximate camera views; not confirmed to match the owner screenshot.'},indent=2))
