"""Render an unsaved native ocean shoreline-gate shader experiment."""
from pathlib import Path
import sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
level='L_BeachMorning' if '--morning' in sys.argv else 'L_BeachPreview'
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(6)
baseline='--baseline' in sys.argv
hide_shore='--hide-shore' in sys.argv
if hide_shore:execute("actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='SM_Shore_1m_Provisional');a.set_actor_hidden_in_game(True)")
if not baseline:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_v44_shore_gate.py'))+')');time.sleep(20)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 for tag,x,y,z,yaw,pitch in [('spawnshore',14500,-3900,400,-90,-14),('e462',46200,13900,500,-4,-12)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(6)
  for i in range(8):
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});ims=[v for v in r['result']['content'] if v.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/v44-gated-ocean-{'hidden-shore' if hide_shore else 'baseline' if baseline else 'textured-mid'}-{level}-{tag}-{i:02}.png').write_bytes(base64.b64decode(ims[0]['data']));time.sleep(1)
  print('CAPTURED',tag,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
