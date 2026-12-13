"""Compare lower stock foam bias settings in disposable gameplay views."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck34'))
for tag,value in [('moderate',.4),('high',.5)]:
 execute("a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');m=a.get_water_body_component().get_water_material();lib=unreal.MaterialEditingLibrary;assert m.get_name()=='MI_NativeFoamBiasTrial';assert lib.set_material_instance_scalar_parameter_value(m,'Height Bias',"+str(value)+");lib.update_material_instance(m)")
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))");time.sleep(8)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920});ims=[i for i in r['result']['content'] if i.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/native-foam-bias-{tag}-shore.png').write_bytes(base64.b64decode(ims[0]['data']));print('Captured',tag,flush=True)
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
