"""Attribute the E462 pale strip in a fixed unsaved Daylight50 gameplay view."""

import argparse
from contextlib import contextmanager
import re
import time

import capture_m01_waterline_motion as motion


VIEW = motion.VIEWS['e462-east']
PHASE = 20.
WATER_RENDER = 'r.Water.WaterMesh.EnableRendering'
SURFACES = {
    'joined-floor': 'SM_E462_JoinedFloor',
    'route-shelf': 'SM_E462_RouteShelf',
    'far-visible': 'SM_E462_FarVisible',
    'coast-inset': 'SM_Coast_1m_Provisional',
    'coast-connector': 'SM_Coast_Connector_Provisional',
    'shore-continuous': 'Continuous shoreline replacement',
    'shore-combined': 'Combined shoreline replacement',
    'cudem-bed': 'CUDEM seabed - provisional',
}


def frame(editor, output, name):
    pose = motion.snapshot(editor, output / f'{name}-pose.json', VIEW, PHASE)
    return motion.capture(editor, pose['world_path'], output / f'{name}.png')


def trace(editor, output):
    centres = [(u, v) for v in [.335, .343, .35, .355, .36, .365, .371, .378, .39]
               for u in [.28, .32, .36, .40, .44, .48, .52, .56, .60, .64, .68]]
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc = unreal.GameplayStatics.get_player_controller(w, 0)
p = unreal.GameplayStatics.get_player_character(w, 0)
width, height = pc.get_viewport_size()
rows = []
def position(v):
    return [v.x/100., -v.y/100., v.z/100.]
for u, v in {centres!r}:
    origin, direction = pc.deproject_screen_position_to_world(u*width, v*height)
    ignore = [p]
    stack = []
    for _ in range(3):
        result = unreal.SystemLibrary.line_trace_single(w, origin, origin+direction*150000.,
            unreal.TraceTypeQuery.ECC_VISIBILITY, True, ignore, unreal.DrawDebugTrace.NONE, True)
        if not result:
            break
        hit = result.to_dict()
        if not hit['blocking_hit']:
            break
        a, c = hit['hit_actor'], hit['hit_component']
        ignore.append(a)
        asset, material = None, None
        if isinstance(c, unreal.StaticMeshComponent):
            asset = c.get_editor_property('static_mesh').get_path_name()
            material = c.get_material(0).get_path_name()
        stack.append(dict(label=a.get_actor_label(), asset=asset, material=material, hit=position(hit['location'])))
    # Project the unrefracted ray to the project's approximate 0.825 m still-water plane.
    t = (82.5-origin.z)/direction.z if abs(direction.z) > .00001 else -1
    rows.append(dict(uv=[u,v],hits=stack,still_water_xy=position(origin+direction*t) if t > 0 else None))
surfaces=[]
for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor):
    c=a.static_mesh_component
    center, radius=a.get_actor_bounds(False,False)
    if center.x+radius.x < 45500. or center.x-radius.x > 125000. or center.y+radius.y < 8500. or center.y-radius.y > 17500.:
        continue
    mesh=c.get_editor_property('static_mesh')
    surfaces.append(dict(label=a.get_actor_label(), asset=mesh.get_path_name() if mesh else None,
        center=position(center), extent=[radius.x/100.,radius.y/100.,radius.z/100.],
        component_visible=c.get_editor_property('visible'), hidden_in_game=c.get_editor_property('hidden_in_game'),
        collision=str(c.get_collision_enabled()), material=c.get_material(0).get_path_name() if c.get_material(0) else None))
with open({str(output / 'traces.json')!r},'x',encoding='utf-8') as f:
    json.dump(dict(viewport=[width,height], samples=rows, surfaces=surfaces),f,indent=2)
''')


@contextmanager
def hide(editor, label):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
a, = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor) if a.get_actor_label() == {label!r}]
c = a.static_mesh_component
assert c.get_editor_property('visible')
unreal._m01_strip_control = c, c.get_collision_enabled()
c.set_visibility(False)
assert not c.get_editor_property('visible') and c.get_collision_enabled() == unreal._m01_strip_control[1]
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
c, collision = unreal._m01_strip_control
c.set_visibility(True)
assert c.get_editor_property('visible') and c.get_collision_enabled()==collision
del unreal._m01_strip_control
''')


@contextmanager
def hide_water(editor):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
assert unreal.SystemLibrary.get_console_variable_int_value({WATER_RENDER!r}) == 1
unreal.SystemLibrary.execute_console_command(w, {WATER_RENDER + ' 0'!r})
assert unreal.SystemLibrary.get_console_variable_int_value({WATER_RENDER!r}) == 0
''')
    try:
        yield
    finally:
        editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, {WATER_RENDER + ' 1'!r})
assert unreal.SystemLibrary.get_console_variable_int_value({WATER_RENDER!r}) == 1
''')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--surface', action='append', choices=SURFACES)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a unique simple label')
    expected = {'day': motion.EXPECTED_DAY, 'morning': motion.EXPECTED_MORNING}
    if motion.hashes(motion.TARGET) != expected:
        raise RuntimeError('Expected the verified Daylight50 maps')
    output = motion.REPORTS / f'm01-e462-pale-strip-{args.run}'
    output.mkdir()
    editor = motion.Editor(motion.TARGET / 'Sanctuary.uproject', args.port)
    selected = tuple(dict.fromkeys(args.surface or SURFACES))
    frames = {}
    with motion.play(editor, 'day'):
        motion.camera_and_waves(editor, output, 'e462', VIEW)
        editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime {PHASE}')
''')
        time.sleep(2.)
        frames['baseline'] = frame(editor, output, 'baseline')
        trace(editor, output)
        with hide_water(editor):
            time.sleep(2.)
            frames['without-water'] = frame(editor, output, 'without-water')
        for key in selected:
            with hide(editor, SURFACES[key]):
                time.sleep(2.)
                frames[f'without-{key}'] = frame(editor, output, f'without-{key}')
        time.sleep(2.)
        frames['restored'] = frame(editor, output, 'restored')
    if motion.hashes(motion.TARGET) != expected:
        raise RuntimeError('An isolated map changed during the unsaved comparison')
    motion.write_json(output / 'complete.json', {'saved_maps': expected, 'editor': editor.identity,
                      'view': VIEW, 'phase': PHASE, 'surfaces': {key:SURFACES[key] for key in selected}, 'frames': frames})


if __name__ == '__main__':
    main()
