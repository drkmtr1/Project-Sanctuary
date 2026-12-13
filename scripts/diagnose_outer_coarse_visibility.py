"""Toggle coarse land visibility in disposable PIE to identify far wedges."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck36'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(133000,63400,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw=50,roll=0))");time.sleep(6)
 for phase in ('visible','hidden'):
  if phase=='hidden':
   execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=[x for x in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor) if x.get_actor_label()=='SM_AOI_10m_Provisional'];assert len(a)==1;a[0].set_actor_hidden_in_game(True)");time.sleep(4)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[v for v in r['result']['content'] if v.get('type')=='image']
  if len(images)!=1:raise RuntimeError('Expected a frame')
  (ROOT/f'reports/local/outer-coarse-{phase}.png').write_bytes(base64.b64decode(images[0]['data']))
  print('Captured',phase,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
