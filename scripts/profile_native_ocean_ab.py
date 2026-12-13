"""Directional PIE GPU comparison with view-checked water visibility toggles."""
import statistics
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
report={}
try:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); p.set_actor_location(unreal.Vector(19000,0,400),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-5,yaw=0,roll=0))")
    for native in (False,True):
        execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); aa=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor); get=lambda label: next(x for x in aa if x.get_actor_label()==label); old=get('Ocean plane - datum and material approximation'); ocean=get('Disposable native ocean'); zone=get('Disposable native ocean zone'); floor=get('Disposable CUDEM seabed'); old.set_actor_hidden_in_game("+str(native)+"); ocean.set_actor_hidden_in_game("+str(not native)+"); floor.set_actor_hidden_in_game("+str(not native)+"); zone.get_editor_property('water_mesh').set_visibility("+str(native)+",True)")
        time.sleep(8);samples=[]
        for _ in range(24):
            response=call('PerfToolset.StatsToolset','GetFrameTimings',{});samples.append(response['result']['structuredContent']['returnValue']);time.sleep(.25)
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
        if len(images)!=1:raise RuntimeError('Expected one viewport image')
        label='native' if native else 'original';(ROOT/f'reports/local/native-ocean-ab-{label}.png').write_bytes(base64.b64decode(images[0]['data']))
        report[label]={'gpu_median_ms':statistics.median(s['gpuMs'] for s in samples),'frame_median_ms':statistics.median(s['frameMs'] for s in samples),'samples':samples}
        print(label,report[label]['gpu_median_ms'],flush=True)
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
report['limits']='Hidden editor PIE, fixed view and sequential samples; visualization toggles must be checked in captured images. Not standalone, full-route or display performance.'
(ROOT/'reports/local/native-ocean-ab-profile.json').write_text(json.dumps(report,indent=2)+'\n')
