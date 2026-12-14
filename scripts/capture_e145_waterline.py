"""Inspect camera positions close to the water surface in disposable PIE."""
from pathlib import Path
import sys,json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(6)
facing='--facing' in sys.argv
if facing:execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e145_facing_normals.py'))+')');time.sleep(20)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
state=ROOT/'reports/local/e145-deep-waterline-state.json';rows=[]
try:
 for tag,z in [('below',-5),('near',12.5),('above',30)]:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_enable_collision(False);p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_FLYING);p.set_actor_location(unreal.Vector(14500,-12000,"+str(z)+"),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)");time.sleep(5)
  execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);c=unreal.GameplayStatics.get_player_camera_manager(w,0).get_camera_location();q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'player_cm':[q.x,q.y,q.z],'camera_cm':[c.x,c.y,c.z]}))");sample=json.loads(state.read_text());sample['tag']=tag;rows.append(sample)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachMorning.L_BeachMorning'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
  (ROOT/f"reports/local/e145-deep-waterline-{'facing' if facing else 'baseline'}-{tag}.png").write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',sample,flush=True)
finally:
 (ROOT/f"reports/local/e145-deep-waterline-{'facing' if facing else 'baseline'}.json").write_text(json.dumps({'samples':rows,'limitation':'Forced flying/collision off, static phase; not a gameplay crossing test.'},indent=2))
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
