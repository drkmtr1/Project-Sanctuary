"""Capture fixed-phase baseline or no-refraction diagnostic in a disposable map."""
from pathlib import Path
import sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachMorning')");time.sleep(6)
no_refraction='--no-refraction' in sys.argv
no_absorption='--no-absorption' in sys.argv
specular='--specular-clamp' in sys.argv
one_sided='--one-sided' in sys.argv
facing='--facing-normals' in sys.argv
if sum((no_refraction,no_absorption,specular,one_sided,facing))>1:raise RuntimeError('Select only one diagnostic')
if no_refraction or no_absorption or specular or one_sided or facing:
 script='trial_e145_no_refraction.py' if no_refraction else 'trial_e145_no_absorption.py' if no_absorption else 'trial_e145_specular_clamp.py' if specular else 'trial_e145_one_sided.py' if one_sided else 'trial_e145_facing_normals.py'
 execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal'/script))+')');time.sleep(20)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(10)
try:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(14500,-3900,400),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw=-90,roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20',pc)");time.sleep(8)
 r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachMorning.L_BeachMorning'},'maxResolution':1280});ims=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(ims)==1
 path=ROOT/('reports/local/e145-fixed-no-refraction.png' if no_refraction else 'reports/local/e145-fixed-no-absorption.png' if no_absorption else 'reports/local/e145-fixed-specular-clamp.png' if specular else 'reports/local/e145-fixed-one-sided.png' if one_sided else 'reports/local/e145-fixed-facing-normals.png' if facing else 'reports/local/e145-fixed-native-baseline.png');path.write_bytes(base64.b64decode(ims[0]['data']));print('CAPTURED',path)
finally:execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
