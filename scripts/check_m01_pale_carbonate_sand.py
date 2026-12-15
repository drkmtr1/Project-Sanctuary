"""Compare unsaved dry sand material variants in the isolated Daylight50 editor."""

import argparse
from contextlib import contextmanager
import json
import re
import time

import numpy as np

import capture_m01_waterline_motion as motion
import check_m01_daylight_route as daylight
import check_m01_dry_wedge_lighting as timing
from stage_m01_daylight_50 import immutable_content


MATERIALS = ('M_ParkLawn', 'M_Sand03_Approx')
MODES = ('baseline', 'pale', 'pale-fine')
WAVE_PHASE = 20.
DRY_GATE = '''
float dry = smoothstep(96.0, 165.0, Position.z);
float beach = 1.0 - smoothstep(500.0, 900.0, Position.z);
return dry * beach;
'''
PALE_COLOR = (.78, .75, .71)
PALE_WEIGHT = .28
FINE_NORMAL_STRENGTH = .24
PROFILE_ORDER = ('baseline', 'pale-fine', 'pale-fine', 'baseline')
VIEWS = {
    'north-grain': ('02-north-beach', -43.),
    'north-beach': ('02-north-beach', None),
    'inland-dune': ('03-inland-dune', None),
    'central-shallows': ('04-central-shallows', None),
    'central-wash': ('05-central-wash', None),
    'central-grain': ('05-central-wash', -42.),
}
# Inspected baseline regions, expressed in normalized image coordinates.
REGIONS = {
    'day-north-grain': {'sunlit_sand': (.06, .27, .44, .86)},
    'day-north-beach': {'sunlit_sand': (.09, .55, .36, .90)},
    'day-inland-dune': {'sunlit_sand': (.09, .61, .65, .89), 'lawn': (.67, .47, .88, .52)},
    'day-central-shallows': {'sunlit_sand': (.42, .75, .89, .93), 'water': (.05, .47, .32, .61)},
    'day-central-wash': {'sunlit_sand': (.22, .68, .72, .92), 'water': (.69, .32, .93, .45)},
    'morning-north-grain': {'sand': (.08, .27, .43, .73)},
    'morning-central-wash': {'sand': (.26, .67, .71, .9), 'water': (.69, .32, .93, .45)},
}


def create_materials(editor, tag, audit_path, install_project=None):
    editor.python(f'''
import json, unreal
from pathlib import Path
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor()
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib = unreal.MaterialEditingLibrary
mp = unreal.MaterialProperty
unreal._sanctuary_sand_variants = {{}}
audit = {{}}
install_project = {str(install_project) if install_project else None!r}
if install_project:
    assert Path(unreal.SystemLibrary.get_project_directory()).resolve() == Path(install_project).resolve()

def graph(m, root):
    remaining = [root]
    visited = {{}}
    while remaining:
        expression = remaining.pop()
        if expression and expression.get_name() not in visited:
            visited[expression.get_name()] = expression
            remaining.extend(lib.get_inputs_for_material_expression(m, expression))
    return visited

def sand_inputs(m):
    base = lib.get_material_property_input_node(m, mp.MP_BASE_COLOR)
    normal = lib.get_material_property_input_node(m, mp.MP_NORMAL)
    if m.get_name().startswith('M_ParkLawn'):
        base = graph(m, base)['MaterialExpressionLinearInterpolate_0']
        normal = graph(m, normal)['MaterialExpressionLinearInterpolate_1']
        return (lib.get_inputs_for_material_expression(m, base)[0],
                lib.get_inputs_for_material_expression(m, normal)[0], base)
    return base, normal, None

def examine(m, color, normal):
    cls = 'MaterialExpressionLinearInterpolate'
    assert color.get_class().get_name() == normal.get_class().get_name() == cls
    color_tex = lib.get_inputs_for_material_expression(m, color)[0]
    normal_tex = lib.get_inputs_for_material_expression(m, normal)[1]
    uv = lib.get_inputs_for_material_expression(m, color_tex)[0]
    row = dict(uv_per_cm=uv.get_editor_property('const_b'),
               color_blend=color.get_editor_property('const_alpha'),
               normal_strength=normal.get_editor_property('const_alpha'),
               color_texture=color_tex.get_editor_property('texture').get_path_name(),
               normal_texture=normal_tex.get_editor_property('texture').get_path_name())
    assert abs(row['uv_per_cm']-.008) < 1e-5 and abs(row['color_blend']-.28) < 1e-4, row
    assert abs(row['normal_strength']-.4) < 1e-4, row
    return row

for mode in {MODES[1:] if install_project is None else ('pale-fine',)!r}:
    materials = {{}}
    for name in {MATERIALS!r}:
        source = '/Game/GeneratedLocal/Materials/' + name
        destination = '/Game/GeneratedLocal/M01CarbonateQA/' + name + '_' + mode.replace('-', '_') + '_{tag}'
        if install_project:
            m = assets.load_asset(source)
        else:
            assert not assets.does_asset_exist(destination)
            m = assets.duplicate_asset(source, destination)
        assert m
        color, normal, parent = sand_inputs(m)
        audit[name] = examine(m, color, normal)
        position = lib.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -1200, 5000)
        gate = lib.create_material_expression(m, unreal.MaterialExpressionCustom, -900, 5000)
        assert lib.add_custom_input(gate, 'Position') == 1
        gate.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        gate.set_editor_property('code', {DRY_GATE!r})
        assert lib.connect_material_expressions(position, '', gate, 'Position')
        weight = lib.create_material_expression(m, unreal.MaterialExpressionMultiply, -650, 4900)
        weight.set_editor_property('const_b', {PALE_WEIGHT})
        assert lib.connect_material_expressions(gate, '', weight, 'A')
        target = lib.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -650, 4700)
        target.set_editor_property('constant', unreal.LinearColor(*{PALE_COLOR!r}, a=1.))
        tint = lib.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -350, 4700)
        assert lib.connect_material_expressions(color, '', tint, 'A')
        assert lib.connect_material_expressions(target, '', tint, 'B')
        assert lib.connect_material_expressions(weight, '', tint, 'Alpha')
        if parent:
            assert lib.connect_material_expressions(tint, '', parent, 'A')
        else:
            assert lib.connect_material_property(tint, '', mp.MP_BASE_COLOR)
        if mode == 'pale-fine':
            relief = lib.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -500, 5260)
            relief.set_editor_property('const_a', .4)
            relief.set_editor_property('const_b', {FINE_NORMAL_STRENGTH})
            assert lib.connect_material_expressions(gate, '', relief, 'Alpha')
            assert lib.connect_material_expressions(relief, '', normal, 'Alpha')
        errors = lib.recompile_material(m)
        assert not errors, errors
        materials[name] = m
    unreal._sanctuary_sand_variants[mode] = materials
if install_project:
    for m in unreal._sanctuary_sand_variants['pale-fine'].values():
        assert assets.save_loaded_asset(m, only_if_is_dirty=False)
with open({str(audit_path)!r}, 'x', encoding='utf-8') as stream:
    json.dump(audit, stream, indent=2)
''')


@contextmanager
def apply_variant(editor, mode, destination=None):
    if mode == 'baseline':
        yield
        return
    try:
        editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
alternatives = unreal._sanctuary_sand_variants[{mode!r}]
unreal._sanctuary_sand_originals = []
found = []
for actor in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor):
    component = actor.static_mesh_component
    for slot in range(component.get_num_materials()):
        original = component.get_material(slot)
        if not original or original.get_name() not in alternatives:
            continue
        replacement = alternatives[original.get_name()]
        mesh = component.get_editor_property('static_mesh')
        collision = component.get_collision_enabled()
        unreal._sanctuary_sand_originals.append((component, slot, original, mesh, collision))
        component.set_material(slot, replacement)
        assert component.get_material(slot) == replacement
        found.append(dict(actor=actor.get_actor_label(), slot=slot, mesh=mesh.get_path_name(),
                          original=original.get_path_name(), collision=str(collision)))
assert {{row['original'].split('.')[-1] for row in found}} == set(alternatives), found
path = {None if destination is None else str(destination)!r}
if path:
    with open(path, 'x', encoding='utf-8') as stream:
        json.dump(found, stream, indent=2)
''')
        yield
    finally:
        editor.python('''
import unreal
for component, slot, original, mesh, collision in getattr(unreal, '_sanctuary_sand_originals', []):
    component.set_material(slot, original)
    assert component.get_material(slot) == original
    assert component.get_editor_property('static_mesh') == mesh and component.get_collision_enabled() == collision
unreal._sanctuary_sand_originals = []
''')


def fixed_camera(editor, source, pitch):
    e, n, feet = [float(source[key]) for key in ('E', 'N', 'feet')]
    heading = float(source['grid_heading_deg'])
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w, 0)
pc = unreal.GameplayStatics.get_player_controller(w, 0)
p.character_movement.stop_movement_immediately()
p.set_actor_enable_collision(False)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_FLYING)
target = unreal.Vector({100*e!r}, {-100*n!r}, {100*(feet+.96)!r})
p.set_actor_location(target, False, True)
position = p.get_actor_location()
assert max(abs(getattr(position, axis)-getattr(target, axis)) for axis in ('x','y','z')) < .1
pc.set_control_rotation(unreal.Rotator(pitch={pitch!r}, yaw={(heading-90.)%360.!r}, roll=0.))
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime {WAVE_PHASE}')
''')
    time.sleep(3.)
    return e, n, heading, pitch


def fixed_views(editor, output, scene, mode, sources, captures):
    names = VIEWS if scene == 'day' else ('north-grain', 'central-wash')
    for name in names:
        source_name, pitch = VIEWS[name]
        source = sources[source_name]
        view = (scene, *fixed_camera(editor, source, source['pitch'] if pitch is None else pitch))
        stem = f'{scene}-{mode}-{name}'
        pose = motion.snapshot(editor, output / f'{stem}-pose.json', view, WAVE_PHASE)
        captures[stem] = motion.capture(editor, pose['world_path'], output / f'{stem}.png')
        captures[stem]['camera'] = pose['camera']
        baseline = captures[f'{scene}-baseline-{name}']
        assert max(abs(a-b) for a, b in zip(pose['camera'], baseline['camera'])) < .002
        assert captures[stem]['dimensions_px'] == baseline['dimensions_px']
        print(stem, flush=True)


def collision(editor, destination, points):
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
player = unreal.GameplayStatics.get_player_character(w, 0)
rows = []
for e, n in {points!r}:
    result = unreal.SystemLibrary.line_trace_single(
        w, unreal.Vector(e*100, -n*100, 1000), unreal.Vector(e*100, -n*100, -200),
        unreal.TraceTypeQuery.ECC_VISIBILITY, True, [player], unreal.DrawDebugTrace.NONE, True)
    fields = result.to_dict() if result else {{}}
    assert fields.get('blocking_hit'), (e, n)
    q, normal = fields['location'], fields['impact_normal']
    rows.append(dict(actor=fields['hit_actor'].get_actor_label(), xyz=[q.x/100., -q.y/100., q.z/100.],
                     normal_xyz=[normal.x, -normal.y, normal.z]))
with open({str(destination)!r}, 'x', encoding='utf-8') as stream:
    json.dump(dict(vertical=rows), stream, indent=2)
''')
    return json.loads(destination.read_text(encoding='utf-8'))


def profiles(editor, output, run, source):
    timing.CSV_ROOT = motion.TARGET / 'Saved/Profiling/CSV'
    fixed_camera(editor, source, source['pitch'])
    result = []
    for index, mode in enumerate(PROFILE_ORDER):
        with apply_variant(editor, mode):
            time.sleep(6.)
            name = f'm01_sand_{run}_{index}_{mode.replace("-", "_")}'
            result.append({'mode': mode, 'stats': timing.wait_csv(editor, name, output)})
            print('profile', index, mode, result[-1]['stats'], flush=True)
    return result


def image_evidence(output):
    result = {}
    for key, regions in REGIONS.items():
        scene, name = key.split('-', 1)
        images = {
            mode: timing.read_image(output / f'{scene}-{mode}-{name}.png')
            for mode in MODES
        }
        height, width = images['baseline'].shape[:2]
        result[key] = {}
        for region, bounds in regions.items():
            left, top, right, bottom = (round(value * dimension) for value, dimension in
                                        zip(bounds, (width, height, width, height)))
            baseline = images['baseline'][top:bottom, left:right].astype(float)
            rows = {}
            for mode, image in images.items():
                crop = image[top:bottom, left:right].astype(float)
                luma = timing.luma(crop)
                grain_gradient = (np.abs(np.diff(luma, axis=0)).mean()
                                  + np.abs(np.diff(luma, axis=1)).mean()) / 2.
                rows[mode] = {
                    'mean_luma_255': float(luma.mean()),
                    'mean_red_minus_blue_255': float((crop[..., 0] - crop[..., 2]).mean()),
                    'mean_abs_rgb_difference_255': float(np.abs(crop - baseline).mean()),
                    'mean_neighbor_luma_difference_255': float(grain_gradient),
                    'percent_any_channel_250_or_more': float(100. * (crop.max(axis=2) >= 250).mean()),
                }
            result[key][region] = {'bounds_px': [left, top, right, bottom], 'metrics': rows}
    motion.write_json(output / 'image-evidence.json', result)


def exposure_control(editor, output, sources):
    captures = {}
    with motion.play(editor, 'day'):
        editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal._sanctuary_eye_adaptation = unreal.SystemLibrary.get_console_variable_int_value('r.EyeAdaptationQuality')
unreal.SystemLibrary.execute_console_command(w, 'r.EyeAdaptationQuality 0')
assert unreal.SystemLibrary.get_console_variable_int_value('r.EyeAdaptationQuality') == 0
''')
        try:
            for name in ('central-shallows', 'central-wash'):
                source_name, _ = VIEWS[name]
                source = sources[source_name]
                view = ('day', *fixed_camera(editor, source, source['pitch']))
                for index, mode in enumerate(PROFILE_ORDER):
                    with apply_variant(editor, mode):
                        time.sleep(5.)
                        stem = f'{name}-{index}-{mode}'
                        pose = motion.snapshot(editor, output / f'{stem}-pose.json', view, WAVE_PHASE)
                        captures[stem] = motion.capture(editor, pose['world_path'], output / f'{stem}.png')
                        captures[stem]['camera'] = pose['camera']
                        reference = captures[f'{name}-0-baseline']
                        assert max(abs(a-b) for a, b in zip(pose['camera'], reference['camera'])) < .002
                        assert captures[stem]['dimensions_px'] == reference['dimensions_px']
                        print(stem, flush=True)
        finally:
            editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, f'r.EyeAdaptationQuality {unreal._sanctuary_eye_adaptation}')
''')
    return captures


def exposure_evidence(output):
    result = {}
    for name in ('central-shallows', 'central-wash'):
        images = [timing.read_image(output / f'{name}-{index}-{mode}.png')
                  for index, mode in enumerate(PROFILE_ORDER)]
        height, width = images[0].shape[:2]
        rows = {}
        for region, bounds in REGIONS[f'day-{name}'].items():
            left, top, right, bottom = (round(value * dimension) for value, dimension in
                                        zip(bounds, (width, height, width, height)))
            crops = [image[top:bottom, left:right].astype(float) for image in images]
            rows[region] = [{'mode': mode, 'mean_luma_255': float(timing.luma(crop).mean()),
                'mean_abs_rgb_difference_from_first_baseline_255': float(np.abs(crop-crops[0]).mean())}
                for mode, crop in zip(PROFILE_ORDER, crops)]
        result[name] = rows
    motion.write_json(output / 'exposure-evidence.json', result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--exposure-control-only', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+', args.run):
        parser.error('Use a unique simple run label')
    expected = {'day': motion.EXPECTED_DAY, 'morning': motion.EXPECTED_MORNING}
    if motion.hashes(motion.TARGET) != expected:
        raise RuntimeError('Expected the verified Daylight50 maps')
    preserved = immutable_content(motion.TARGET)
    output = motion.REPORTS / f'm01-pale-carbonate-{args.run}'
    output.mkdir()
    sources = daylight.known_views()
    points = daylight.probe_plan()[::6]
    editor = motion.Editor(motion.TARGET / 'Sanctuary.uproject', args.port)
    captures = {}
    hits = {}
    performance = []
    try:
        create_materials(editor, args.run, output / 'original-graph.json')
        print('audited duplicated materials', flush=True)
        if args.exposure_control_only:
            captures = exposure_control(editor, output, sources)
            motion.write_json(output / 'complete.json', {'editor': editor.identity, 'saved_maps': expected,
                'wave_override_seconds': WAVE_PHASE, 'eye_adaptation_quality': 0, 'captures': captures})
            exposure_evidence(output)
            return
        for scene in ('day', 'morning'):
            with motion.play(editor, scene):
                for mode in MODES:
                    with apply_variant(editor, mode, output / f'{scene}-{mode}-assignments.json'):
                        if scene == 'day':
                            hits[mode] = collision(editor, output / f'{mode}-collision.json', points)
                        fixed_views(editor, output, scene, mode, sources, captures)
                if scene == 'day':
                    performance = profiles(editor, output, args.run, sources['05-central-wash'])
    finally:
        if motion.hashes(motion.TARGET) != expected or immutable_content(motion.TARGET) != preserved:
            raise RuntimeError('The transient experiment changed saved project files')
    comparisons = {mode: daylight.compare_probes(hits['baseline'], hits[mode]) for mode in MODES[1:]}
    motion.write_json(output / 'complete.json', {'editor': editor.identity, 'saved_maps': expected,
        'wave_override_seconds': WAVE_PHASE, 'captures': captures, 'collision': comparisons,
        'performance': performance, 'shader_gate': DRY_GATE.strip(), 'pale_weight': PALE_WEIGHT,
        'pale_linear_color': PALE_COLOR, 'fine_normal_strength': FINE_NORMAL_STRENGTH})
    image_evidence(output)


if __name__ == '__main__':
    main()
