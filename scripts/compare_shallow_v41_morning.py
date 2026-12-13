"""Compare saved trial and v40-control terrain in the same morning view."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck32'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(8)
for variant in ('trial','control'):
 execute("a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();old=next(x for x in a if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional');new=next(x for x in a if x.get_actor_label()=='Shallow tapered trial');old.set_actor_hidden_in_game("+str(variant=='trial')+");old.set_actor_enable_collision("+str(variant=='control')+");new.set_actor_hidden_in_game("+str(variant=='control')+");new.set_actor_enable_collision("+str(variant=='trial')+")")
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(12)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))");time.sleep(8)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachMorning.L_BeachMorning'},'maxResolution':1920});ims=[i for i in r['result']['content'] if i.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/shallow-v41-morning-control-{variant}.png').write_bytes(base64.b64decode(ims[0]['data']));print('Captured',variant,flush=True)
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
