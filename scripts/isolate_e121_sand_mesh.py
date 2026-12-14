"""Temporarily hide one terrain mesh at a time to locate an offshore ridge."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(12100,-7300,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-25,yaw=17,roll=0))");time.sleep(6)
 for tag,label in [('baseline',None),('hidden-shore','SM_Shore_1m_Provisional'),('hidden-gap','Shallow waterguided trial'),('hidden-seabed','CUDEM seabed - provisional')]:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();aa=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor);labels=['SM_Shore_1m_Provisional','Shallow waterguided trial','CUDEM seabed - provisional'];[(a.set_actor_hidden_in_game(a.get_actor_label()=="+repr(label)+")) for a in aa if a.get_actor_label() in labels]")
  time.sleep(4)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});ims=[i for i in r['result']['content'] if i.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/e121-sand-isolate-{tag}.png').write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',tag,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
