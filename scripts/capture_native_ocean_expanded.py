"""Inspect the expanded native zone at verified beach and Lanikai positions."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
state=ROOT/'.local/native-ocean-expanded-position.json'; rows={}
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(12)
try:
    for name,x,y,z,yaw,pitch in [('spawn',19000,0,400,0,-5),('lanikai',117323,39530,500,4.79,0)]:
        execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector({x},{y},{z}),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
        time.sleep(8)
        execute("import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); q=p.get_actor_location(); open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))")
        position=json.loads(state.read_text()); rows[name]=position
        if abs(position['x']-x)>10 or abs(position['y']-y)>10 or not position['grounded']: raise RuntimeError('Unexpected viewpoint '+str(position))
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[a for a in result.get('result',{}).get('content',[]) if a.get('type')=='image']
        if len(images)!=1:raise RuntimeError('Expected one viewport image')
        (ROOT/f'reports/local/native-ocean-expanded-{name}.png').write_bytes(base64.b64decode(images[0]['data']))
        print('Captured verified native viewpoint',name,position,flush=True)
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
(ROOT/'reports/local/native-ocean-expanded-positions.json').write_text(json.dumps(rows,indent=2)+'\n')
