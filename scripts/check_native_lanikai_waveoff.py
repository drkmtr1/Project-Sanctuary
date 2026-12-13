"""Compare native expanded-zone Lanikai with and without waves in PIE."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(10)
try:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); p.set_actor_location(unreal.Vector(117323,39530,500),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw=4.79,roll=0))")
    time.sleep(8)
    for variant in ('waves','flat'):
        if variant=='flat':
            execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); a=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean); assert len(a)==1; a[0].set_water_waves(None)")
            time.sleep(8)
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
        if len(images)!=1:raise RuntimeError('Expected one viewport image')
        (ROOT/f'reports/local/native-ocean-lanikai-{variant}.png').write_bytes(base64.b64decode(images[0]['data']))
        print('Captured Lanikai',variant,flush=True)
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
