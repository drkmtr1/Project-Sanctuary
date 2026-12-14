"""Diagnostic: change only Gerstner steepness in an unsaved project copy."""
from pathlib import Path
import json
h = Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject', '.local/ProductionCheckE462/Sanctuary.uproject'))
state=ROOT/'reports/local/e216-steepness-waves.json'
rows={}
for tag, steepness in [('zero',0.0),('small',0.05)]:
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
 time.sleep(6)
 execute("""import unreal,json
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional')
w=unreal.GerstnerWaterWaves(outer=a);g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w)
for key,value in [('num_waves',4),('min_wavelength',500.),('max_wavelength',1800.),('min_amplitude',1.),('max_amplitude',4.),('small_wave_steepness',STEEP),('large_wave_steepness',STEEP)]:g.set_editor_property(key,value)
w.set_editor_property('gerstner_wave_generator',g);a.set_water_waves(w);a.get_water_body_component().set_water_material(unreal.load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean'));a.get_water_body_component().call_method('FillWaterZoneWithOcean');a.get_water_body_component().call_method('FillWaterZoneWithOcean')
waves=w.get_editor_property('gerstner_waves');open(STATE,'w').write(json.dumps([{'amplitude':q.get_editor_property('amplitude'),'wavelength':q.get_editor_property('wave_length'),'steepness':q.get_editor_property('steepness')} for q in waves]))
""".replace('STEEP',repr(steepness)).replace('STATE',repr(str(state))))
 rows[tag]=json.loads(state.read_text());assert len(rows[tag])==4 and all(abs(q['steepness']-steepness)<1e-5 for q in rows[tag])
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(21600,1700,400),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-20,yaw=-90,roll=0))");time.sleep(6)
  for phase in (6,20):
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}',pc)");time.sleep(4)
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/e216-steepness-{tag}-{phase:02}.png').write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',tag,phase,flush=True)
 finally:
  execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
(ROOT/'reports/local/e216-steepness-comparison.json').write_text(json.dumps(rows,indent=2))
