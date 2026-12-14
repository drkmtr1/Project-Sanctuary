"""Isolate pre-existing morning streak with fixed water phase and runtime toggles."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)");time.sleep(8)
 for tag in ('baseline','no-shore-shadow','no-water-reflection','no-water-distance-shadow'):
  if tag=='no-shore-shadow':execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor) if a.get_actor_label()=='SM_Shore_1m_Provisional');unreal._m01_shadow=a.static_mesh_component.get_editor_property('cast_shadow');a.static_mesh_component.set_cast_shadow(False)")
  elif tag=='no-water-reflection':execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor) if a.get_actor_label()=='SM_Shore_1m_Provisional');a.static_mesh_component.set_cast_shadow(unreal._m01_shadow);unreal.SystemLibrary.execute_console_command(w,'r.Water.SingleLayer.Reflection 0')")
  elif tag=='no-water-distance-shadow':execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.SingleLayer.Reflection 1');unreal.SystemLibrary.execute_console_command(w,'r.Water.SingleLayer.DistanceFieldShadow 0')")
  time.sleep(5);r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachMorning.L_BeachMorning'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/e145-morning-path-{tag}.png').write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',tag,flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
