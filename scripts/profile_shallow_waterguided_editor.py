"""Compare stationary PIE GPU timings for the candidate and control floor."""
from pathlib import Path
import statistics
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck34'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(7)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))")
result=[]
try:
 for label in ('control','candidate','control','candidate'):
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor);old=next(x for x in a if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional');new=next(x for x in a if x.get_actor_label()=='Shallow waterguided trial');old.set_actor_hidden_in_game("+str(label=='candidate')+");new.set_actor_hidden_in_game("+str(label=='control')+")")
  time.sleep(8);samples=[]
  for i in range(24):
   r=call('PerfToolset.StatsToolset','GetFrameTimings',{});samples.append(r['result']['structuredContent']['returnValue']);time.sleep(.25)
  row={'variant':label,'samples':samples,'gpu_median_ms':statistics.median(x['gpuMs'] for x in samples),'frame_median_ms':statistics.median(x['frameMs'] for x in samples)};result.append(row);print(label,row['gpu_median_ms'],row['frame_median_ms'],flush=True)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
(ROOT/'reports/local/shallow-waterguided-editor-gpu-comparison.json').write_text(json.dumps({'passes':result,'limitations':'Hidden editor PIE, fixed viewpoint, background throttling and uncontrolled viewport. Frame samples do not represent displayed gameplay; GPU timings are directional only and not a standalone walking benchmark.'},indent=2)+'\n')
