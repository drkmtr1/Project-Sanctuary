"""Sample native-ocean PIE rendering and synthetic grounded walk endpoints."""
import statistics
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
state=ROOT/'.local/native-ocean-walk-state.json'
code="import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; q=p.get_actor_location(); open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))"
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(10)
try:
    execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector(14000,-3300,500),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-10,yaw=0,roll=0))")
    time.sleep(5); execute(code); start=json.loads(state.read_text())
    samples=[]
    for _ in range(24):
        response=call('PerfToolset.StatsToolset','GetFrameTimings',{}); samples.append(response['result']['structuredContent']['returnValue']); time.sleep(.25)
    call('InputToolset.InputToolset','ApplyInput',{'request':{'entries':[{'key':{'keyName':'W'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':2}})
    time.sleep(2); execute(code); end=json.loads(state.read_text())
    result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
    images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
    if len(images)!=1:raise RuntimeError('Expected one viewport image')
    (ROOT/'reports/local/native-ocean-walk-end.png').write_bytes(base64.b64decode(images[0]['data']))
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
travel=((end['x']-start['x'])**2+(end['y']-start['y'])**2)**.5
report={'start':start,'end':end,'travel_cm':travel,'frame_median_ms':statistics.median(s['frameMs'] for s in samples),'gpu_median_ms':statistics.median(s['gpuMs'] for s in samples),'samples':samples,'limitations':'Hidden editor PIE; uncontrolled viewport and possible throttling. Synthetic walk with only two grounding samples, not standalone or physical input. Timings are directional only.'}
(ROOT/'reports/local/native-ocean-pie-walk-profile.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print({k:v for k,v in report.items() if k!='samples'},flush=True)
if not start['grounded'] or not end['grounded'] or travel<500:raise RuntimeError('Unexpected synthetic walk')
