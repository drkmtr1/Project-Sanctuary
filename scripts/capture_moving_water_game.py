"""Capture tessellation controls and moving-water frames in actual PIE."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
for level in ('L_BeachPreview','L_BeachMorning'):
    for variant in ('original','refined','moving'):
        execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"'); a=[x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Ocean plane - datum and material approximation']; assert len(a)==1; c=a[0].static_mesh_component; assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); "+("mesh=assets.load_asset('/Game/GeneratedLocal/Water/SM_MovingWater_Trial'); assert mesh; c.set_static_mesh(mesh); c.set_collision_profile_name('NoCollision'); " if variant!='original' else '')+("mat=assets.load_asset('/Game/GeneratedLocal/Materials/M_MovingWater_Trial'); assert mat; c.set_material(0,mat)" if variant=='moving' else "mat=assets.load_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Provisional'); assert mat; c.set_material(0,mat)"))
        execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'); time.sleep(8)
        try:
            execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector(14500,-3900,400),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0))")
            time.sleep(7)
            for frame in range(4 if variant=='moving' else 1):
                result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1920})
                images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
                if len(images)!=1:raise RuntimeError('Expected one viewport image')
                (ROOT/f'reports/local/moving-water-{level}-{variant}-{frame}.png').write_bytes(base64.b64decode(images[0]['data']))
                print('Captured',level,variant,frame,flush=True)
                time.sleep(1.5)
        finally:
            execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()'); time.sleep(2)
