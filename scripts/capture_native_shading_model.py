"""Inspect Unreal shading models at two verified native-ocean viewpoints."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(10)
try:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); unreal.SystemLibrary.execute_console_command(w,'r.BufferVisualizationTarget ShadingModel'); unreal.SystemLibrary.execute_console_command(w,'viewmode visualizebuffer')")
    for name,x,y,z,yaw,pitch in [('spawn',19000,0,400,0,-5),('lanikai',117323,39530,500,4.79,0)]:
        execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector({x},{y},{z}),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
        time.sleep(8)
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
        if len(images)!=1:raise RuntimeError('Expected one viewport image')
        (ROOT/f'reports/local/native-ocean-shading-{name}.png').write_bytes(base64.b64decode(images[0]['data']))
        print('Captured shading model',name,flush=True)
finally:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); unreal.SystemLibrary.execute_console_command(w,'viewmode lit'); unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
