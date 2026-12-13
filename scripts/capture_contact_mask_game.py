"""Compare water contact trials through actual disposable PIE viewports."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
materials={'baseline':'M_ArtisticFoam_Provisional','control':'M_ContactMask_Control','trial':'M_ContactMask_Trial'}
views=[('west',12450,-5804,400,-104,-20),('center',14500,-3900,400,-90,-14),('east',16500,-2272,400,-65,-25)]
for level in ('L_BeachPreview','L_BeachMorning'):
    for variant,material in materials.items():
        execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"'); a=[x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Ocean plane - datum and material approximation']; assert len(a)==1; m=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset('/Game/GeneratedLocal/Materials/"+material+"'); assert m; a[0].static_mesh_component.set_material(0,m)")
        execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
        time.sleep(7)
        try:
            for name,x,y,z,yaw,pitch in views:
                execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); p=unreal.GameplayStatics.get_player_character(w,0); assert p; p.set_actor_location(unreal.Vector({x},{y},{z}),False,True); unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
                time.sleep(6)
                result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1920})
                images=[x for x in result.get('result',{}).get('content',[]) if x.get('type')=='image']
                if len(images)!=1: raise RuntimeError('Expected one viewport image')
                (ROOT/f'reports/local/contact-mask-{level}-{variant}-{name}.png').write_bytes(base64.b64decode(images[0]['data']))
                print('Captured',level,variant,name,flush=True)
        finally:
            execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
            time.sleep(2)
