"""Compare fixed wave phases at owner-reported and nearby shoreline views.

Runs only in the disposable saved-candidate project. Material switches are PIE
only; wave phases and viewpoint pitch are controlled approximations.
"""
from pathlib import Path
import json

h = Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject', '.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(6)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
time.sleep(10)
state = ROOT / 'reports/local/e216-wave-material.json'
views = [('owner', 21600, 1700, 400, 8, -25),
         ('owner-down', 21600, 1700, 400, 8, -45),
         ('contact', 21600, 1700, 400, -90, -20),
         ('east', 46200, 13900, 500, -4, -12)]
if '--contact-only' in __import__('sys').argv:
 views = [v for v in views if v[0] == 'contact']
materials = [('baseline', '/Water/Materials/WaterSurface/Water_Material_Ocean'), ('candidate', '/Game/GeneratedLocal/Materials/MI_E145FacingNormals')]
try:
 for tag, path in materials:
  execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_actor_label()=='Native ocean - provisional');b=a.get_water_body_component();m=unreal.load_asset("+repr(path)+");assert m;b.set_water_material(m);open("+repr(str(state))+",'w').write(json.dumps({'material':b.get_water_material().get_path_name()}))")
  assert path in json.loads(state.read_text())['material']
  time.sleep(8)
  for view, x, y, z, yaw, pitch in views:
   execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},{z}),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0))")
   time.sleep(5)
   for phase in range(0, 32, 2):
    execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}',pc)")
    time.sleep(.5)
    r = call('SceneCaptureToolset.SceneCaptureToolset', 'CaptureGameViewport', {'world': {'refPath': '/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'}, 'maxResolution': 1280})
    ims = [v for v in r['result']['content'] if v.get('type') == 'image']
    assert len(ims) == 1
    (ROOT / f'reports/local/e216-phases-{tag}-{view}-{phase:02}.png').write_bytes(base64.b64decode(ims[0]['data']))
   print('CAPTURED', tag, view, flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
