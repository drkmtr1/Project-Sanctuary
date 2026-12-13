"""Compare modest four-wave amplitudes in disposable day/morning PIE."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck35'))
for level in ('L_BeachPreview','L_BeachMorning'):
 execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(12)
 for tag,maxamp in [('base-attenuation',4.),('high-attenuation',8.)]:
  code="a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional');w=unreal.GerstnerWaterWaves(outer=a);g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w);g.set_editor_property('num_waves',4);g.set_editor_property('min_wavelength',500.);g.set_editor_property('max_wavelength',1800.);g.set_editor_property('min_amplitude',"+str(maxamp/4)+");g.set_editor_property('max_amplitude',"+str(maxamp)+");w.set_editor_property('gerstner_wave_generator',g);a.set_water_waves(w);a.get_water_body_component().set_editor_property('target_wave_mask_depth',"+str(2048. if maxamp==4. else 8192.)+");a.get_water_body_component().call_method('FillWaterZoneWithOcean');a.get_water_body_component().call_method('FillWaterZoneWithOcean');q=[v.get_editor_property('amplitude') for v in w.get_editor_property('gerstner_waves')];assert len(q)==4 and abs(max(q)-"+str(maxamp)+")<.01;print('WAVE_AMPLITUDES',q)"
  execute(code);execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
  try:
   for name,x,y,z,yaw,pitch in [('shore',14500,-3900,400,-90,-14),('lanikai',117323,39530,500,4.79,0)]:
    execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))");time.sleep(10)
    r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1920});ims=[i for i in r['result']['content'] if i.get('type')=='image'];assert len(ims)==1
    (ROOT/f'reports/local/native-four-waves-{level}-{tag}-{name}.png').write_bytes(base64.b64decode(ims[0]['data']));print('Captured',level,tag,name,flush=True)
  finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
