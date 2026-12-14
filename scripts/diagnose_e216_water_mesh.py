"""Test water mesh settings at a captured shoreline artifact; never save."""
from pathlib import Path
h = Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject', '.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
time.sleep(10)
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_actor_label()=='Native ocean - provisional');m=unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean');assert m;a.get_water_body_component().set_water_material(m);p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(21600,1700,400),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-20,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)")
 time.sleep(8)
 for tag, command in [('baseline', ''), ('no-morph','r.Water.WaterMesh.LODMorphEnabled 0'), ('tess-plus1','r.Water.WaterMesh.TessFactorBias 1'), ('tess-plus2','r.Water.WaterMesh.TessFactorBias 2'), ('tess-minus1','r.Water.WaterMesh.TessFactorBias -1')]:
  if command:
   execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.WaterMesh.LODMorphEnabled 1');unreal.SystemLibrary.execute_console_command(w,"+repr(command)+")")
  time.sleep(5)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280})
  ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
  (ROOT/f'reports/local/e216-mesh-{tag}.png').write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',tag,flush=True)
finally:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.WaterMesh.LODMorphEnabled 1');unreal.SystemLibrary.execute_console_command(w,'r.Water.WaterMesh.TessFactorBias 0');unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
