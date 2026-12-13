"""Compare sampled motion and PIE readback for attenuated native waves."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck35'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(12)
for tag,maxamp,target in [('base',4.,2048.),('attenuated',8.,8192.)]:
 code="a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');w=unreal.GerstnerWaterWaves(outer=a);g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w);g.set_editor_property('num_waves',4);g.set_editor_property('min_wavelength',500.);g.set_editor_property('max_wavelength',1800.);g.set_editor_property('min_amplitude',"+str(maxamp/4)+");g.set_editor_property('max_amplitude',"+str(maxamp)+");w.set_editor_property('gerstner_wave_generator',g);a.set_water_waves(w);a.get_water_body_component().set_editor_property('target_wave_mask_depth',"+str(target)+");a.get_water_body_component().call_method('FillWaterZoneWithOcean');a.get_water_body_component().call_method('FillWaterZoneWithOcean')"
 execute(code);execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
 try:
  out=ROOT/f'reports/local/wave-motion-{tag}-pie.json'
  execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));a=next(x for x in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean) if x.get_actor_label()=='Native ocean - provisional');v=a.get_editor_property('water_waves');open("+repr(str(out))+",'w').write(json.dumps({'amplitudes_cm':[q.get_editor_property('amplitude') for q in v.get_editor_property('gerstner_waves')],'attenuation_depth_cm':a.get_water_body_component().get_editor_property('target_wave_mask_depth')}))");time.sleep(6)
  d=json.loads(out.read_text());assert len(d['amplitudes_cm'])==4 and abs(max(d['amplitudes_cm'])-maxamp)<.01 and abs(d['attenuation_depth_cm']-target)<.1
  for i in range(8):
   r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
   (ROOT/f'reports/local/wave-motion-{tag}-{i:02d}.png').write_bytes(base64.b64decode(ims[0]['data']));time.sleep(1)
  print('Captured motion',tag,d,flush=True)
 finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
