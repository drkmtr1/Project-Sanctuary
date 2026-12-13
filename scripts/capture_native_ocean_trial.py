"""Capture the unsaved native ocean in actual gameplay views."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors(); assert len([x for x in aa if x.get_actor_label()=='Disposable native ocean'])==1")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(12)
try:
    for label,x,y,yaw,pitch in [('center',14500,-3900,-90,-14),('spawn',19000,0,0,-5),('west',12450,-5804,-104,-20)]:
        execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector({x},{y},400),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0)); unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 0')")
        time.sleep(8)
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
        if len(images)!=1:raise RuntimeError('Expected one viewport image')
        (ROOT/f'reports/local/native-ocean-no-terrain-{label}.png').write_bytes(base64.b64decode(images[0]['data']))
        print('Captured native ocean',label,flush=True)
finally:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1'); unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
