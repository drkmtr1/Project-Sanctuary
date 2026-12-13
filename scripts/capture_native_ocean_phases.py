"""Read back PIE native waves and capture four controlled phases."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-ocean-pie-waves.json'
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(10)
try:
    execute("import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); a=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean); assert len(a)==1; wave=a[0].get_editor_property('water_waves'); assert wave; rows=wave.get_editor_property('gerstner_waves'); open("+repr(str(out))+",'w').write(json.dumps({'count':len(rows),'amplitudes_cm':[r.get_editor_property('amplitude') for r in rows],'max_height_cm':wave.get_editor_property('max_wave_height')},indent=2)); p=unreal.GameplayStatics.get_player_character(w,0); p.set_actor_location(unreal.Vector(14500,-3900,400),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))")
    report=json.loads(out.read_text()); print('PIE waves',report,flush=True)
    if report['count']!=4 or max(report['amplitudes_cm'])>4.01:raise RuntimeError('PIE waves differ from trial values')
    for phase in (0,2,4,6):
        execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}')")
        time.sleep(5)
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
        if len(images)!=1:raise RuntimeError('Expected one viewport image')
        (ROOT/f'reports/local/native-ocean-smallwaves-phase-{phase}.png').write_bytes(base64.b64decode(images[0]['data']))
        print('Captured phase',phase,flush=True)
finally:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1'); unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
