"""Capture time-ordered gameplay frames around the Lanikai water edge.

Run with exactly ``baseline`` (RebuildCheck34) or ``candidate``
(RebuildCheck36); the editor must already be running on loopback.
"""
from pathlib import Path
import sys
if len(sys.argv)!=2 or sys.argv[1] not in ('baseline','candidate'):
    raise SystemExit('Choose baseline or candidate')
tag=sys.argv[1]
project='RebuildCheck34' if tag=='baseline' else 'RebuildCheck36'
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9',project))
outdir=ROOT/'reports/local'/('lanikai-edge-motion-'+tag)
if outdir.exists():raise RuntimeError('Refusing to replace prior evidence')
outdir.mkdir(parents=True)
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
frames=[]
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(119500,39100,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-24,yaw=8,roll=0))");time.sleep(6)
 start=time.monotonic()
 for i in range(20):
  result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280})
  images=[v for v in result.get('result',{}).get('content',[]) if v.get('type')=='image']
  if len(images)!=1:raise RuntimeError('Expected one image')
  (outdir/f'{i:03d}.png').write_bytes(base64.b64decode(images[0]['data']))
  frames.append({'frame':i,'elapsed_seconds':round(time.monotonic()-start,3)})
  time.sleep(.15)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
(outdir/'capture.json').write_text(json.dumps({'project':project,'frames':frames,'limitation':'Discrete viewport captures, not a continuous video or the owner\'s exact position.'},indent=2))
print('Captured',tag,len(frames),'frames over',frames[-1]['elapsed_seconds'],'seconds')
