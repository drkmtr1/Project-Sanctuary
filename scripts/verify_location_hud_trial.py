"""Capture and record four headings of the saved disposable HUD trial."""
from pathlib import Path
import sys
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck36'))
morning='--morning' in sys.argv;level='L_BeachMorning' if morning else 'L_BeachPreview';suffix='-morning' if morning else ''
out=ROOT/f'reports/local/location-hud-trial-state{suffix}.json';rows=[]
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 for yaw in (-90,0,90,180):
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(119500,39100,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw={yaw},roll=0))");time.sleep(4)
  code='''
import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);pc=unreal.GameplayStatics.get_player_controller(w,0);q=p.get_actor_location();rot=pc.player_camera_manager.get_camera_rotation();hud=pc.get_hud()
open(OUT,'w').write(json.dumps({'position_cm':[q.x,q.y,q.z],'yaw_degrees':rot.yaw,'hud_class':hud.get_class().get_path_name() if hud else None,'grounded':p.character_movement.is_moving_on_ground()}))
'''.replace('OUT',repr(str(out)))
  execute(code);row=json.loads(out.read_text());rows.append(row)
  if not row['grounded'] or 'BP_LocationHUDTrial' not in (row['hud_class'] or ''):raise RuntimeError('Wrong HUD or camera position '+str(row))
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/location-hud{suffix}-yaw-{yaw}.png').write_bytes(base64.b64decode(images[0]['data']))
  print('HUD view',yaw,row,flush=True)
 if '--relocate' in sys.argv:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(119000,40000,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw=0,roll=0))");time.sleep(4)
  execute(code);row=json.loads(out.read_text());rows.append(row)
  if abs(row['position_cm'][0]-119000)>10 or not row['grounded']:raise RuntimeError('HUD relocation failed '+str(row))
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/location-hud{suffix}-relocate.png').write_bytes(base64.b64decode(images[0]['data']));print('HUD relocate',row,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
out.write_text(json.dumps({'views':rows,'limitation':'PIE captures; visual reading and standalone packaging remain separate checks.'},indent=2))
