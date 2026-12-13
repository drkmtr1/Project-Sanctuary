"""Compare stock native wave generators in a disposable reconstructed map."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck32'))
for variant in ('baseline','varied'):
    execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
    time.sleep(6)
    if variant=='varied':
        execute("o=[a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional']; assert len(o)==1; o=o[0]; w=unreal.GerstnerWaterWaves(outer=o); g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w); g.set_editor_property('num_waves',8); g.set_editor_property('min_wavelength',350.); g.set_editor_property('max_wavelength',2200.); g.set_editor_property('min_amplitude',0.5); g.set_editor_property('max_amplitude',2.5); w.set_editor_property('gerstner_wave_generator',g); o.set_water_waves(w); assert len(w.get_editor_property('gerstner_waves'))==8")
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(12)
    try:
        for name,x,y,z,yaw,pitch in [('spawn',19000,0,400,0,-5),('shore',14500,-3900,400,-90,-14)]:
            execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); p.set_actor_location(unreal.Vector({x},{y},{z}),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
            time.sleep(8)
            result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
            images=[a for a in result.get('result',{}).get('content',[]) if a.get('type')=='image']; assert len(images)==1
            (ROOT/f'reports/local/native-wave-variety-{variant}-{name}.png').write_bytes(base64.b64decode(images[0]['data']))
            print('Captured',variant,name,flush=True)
    finally:
        execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
