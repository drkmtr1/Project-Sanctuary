"""Capture reloaded native-ocean candidate in both lighting presets."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
state=ROOT/'.local/native-ocean-saved-position.json';rows={}
for level in ('L_BeachPreview','L_BeachMorning'):
    execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')")
    time.sleep(6)
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
    try:
        for name,x,y,z,yaw,pitch in [('spawn',19000,0,400,0,-5),('shore',14500,-3900,400,-90,-14),('lanikai',117323,39530,500,4.79,0)]:
            execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); p.set_actor_location(unreal.Vector({x},{y},{z}),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
            time.sleep(8)
            execute("import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); q=p.get_actor_location(); open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))")
            position=json.loads(state.read_text());rows[level+'-'+name]=position
            if abs(position['x']-x)>10 or abs(position['y']-y)>10 or not position['grounded']:raise RuntimeError('Unexpected viewpoint '+str(position))
            result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1920})
            images=[a for a in result.get('result',{}).get('content',[]) if a.get('type')=='image']
            if len(images)!=1:raise RuntimeError('Expected one viewport image')
            (ROOT/f'reports/local/native-ocean-saved-{level}-{name}.png').write_bytes(base64.b64decode(images[0]['data']))
            print('Captured saved candidate',level,name,flush=True)
    finally:
        execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()');time.sleep(2)
(ROOT/'reports/local/native-ocean-saved-positions.json').write_text(json.dumps(rows,indent=2)+'\n')
