"""Capture a bounded time sequence from the disposable moving-water trial."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
level='L_BeachPreview'
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview'); a=[x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Ocean plane - datum and material approximation']; assert len(a)==1; c=a[0].static_mesh_component; assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); mesh=assets.load_asset('/Game/GeneratedLocal/Water/SM_MovingWater_Trial'); mat=assets.load_asset('/Game/GeneratedLocal/Materials/M_MovingWater_Trial'); assert mesh and mat; c.set_static_mesh(mesh); c.set_collision_profile_name('NoCollision'); c.set_material(0,mat)")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(8)
try:
    for name,x,y,yaw,pitch in [('center',14500,-3900,-90,-14),('west',12450,-5804,-104,-20),('east',16500,-2272,-65,-25)]:
        execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector({x},{y},400),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
        time.sleep(6)
        for frame in range(12):
            result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
            images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
            if len(images)!=1: raise RuntimeError('Expected one viewport image')
            (ROOT/f'reports/local/moving-sequence-{name}-{frame:02}.png').write_bytes(base64.b64decode(images[0]['data']))
            time.sleep(.5)
        print('Captured sequence',name,flush=True)
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
