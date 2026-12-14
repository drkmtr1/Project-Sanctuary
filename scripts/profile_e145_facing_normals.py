"""Compare water materials in a disposable editor; not packaged FPS."""
from pathlib import Path
import json,statistics
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(6)
execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/trial_e145_facing_normals.py'))+')');time.sleep(20)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
result=[];state=ROOT/'reports/local/e145-profile-material-state.json'
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)");time.sleep(5)
 for tag,path in [('base','/Water/Materials/WaterSurface/Water_Material_Ocean'),('facing','/Game/GeneratedLocal/Materials/MI_E145FacingNormals'),('base','/Water/Materials/WaterSurface/Water_Material_Ocean'),('facing','/Game/GeneratedLocal/Materials/MI_E145FacingNormals')]:
  code="import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_actor_label()=='Native ocean - provisional');b=a.get_water_body_component();m=unreal.load_asset("+repr(path)+");assert m;b.set_water_material(m);open("+repr(str(state))+",'w').write(json.dumps({'material':b.get_water_material().get_path_name()}))"
  execute(code);actual=json.loads(state.read_text())['material']
  if path not in actual:raise RuntimeError('Water material mismatch '+actual)
  time.sleep(8);samples=[]
  for i in range(20):
   s=call('PerfToolset.StatsToolset','GetFrameTimings',{})['result']['structuredContent']['returnValue'];samples.append(s);time.sleep(.25)
  entry={'label':tag,'material':actual,'gpu_median_ms':statistics.median(s['gpuMs'] for s in samples),'frame_median_ms':statistics.median(s['frameMs'] for s in samples),'samples':samples};result.append(entry);print('PROFILE',tag,entry['gpu_median_ms'],flush=True)
finally:
 (ROOT/'reports/local/e145-facing-editor-profile.json').write_text(json.dumps({'runs':result,'limitation':'Hidden editor PIE, one fixed view; not packaged gameplay FPS or walking performance.'},indent=2));execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
