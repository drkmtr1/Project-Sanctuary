"""Compare a bounded, unsaved wet-sand tint on the diagnosed E462 source-backed terrain."""

import argparse
from contextlib import contextmanager
import json
import re
import time

import capture_m01_waterline_motion as motion
import check_m01_daylight_route as daylight
import check_m01_dry_berm_trial as movement
from stage_m01_daylight_50 import immutable_content


MATERIALS = {
    'SM_Coast_1m_Provisional': 'M_ParkLawn',
    'SM_Coast_Connector_Provisional': 'M_ParkLawn',
    'SM_Beach_5m_Cutout': 'M_ParkLawn',
    'SM_E462_JoinedFloor': 'M_Sand03_Approx',
    'SM_E462_RouteShelf': 'M_Sand03_Approx',
    'Combined shoreline replacement': 'M_Sand03_Approx',
}
CLOSE_VIEW = ('day', 490., -137., 86., -15.)
WALK = [{'start': [490., -137.04], 'end': [501.97077, -136.20292], 'distance_m': 12.}]
PROBES = [(east, north) for east in range(490, 522, 3) for north in range(-147, -120, 4)]
COLOR_FACTOR = '''
float east = smoothstep(48500.0, 49700.0, Position.x) * (1.0 - smoothstep(51600.0, 52800.0, Position.x));
float south = smoothstep(11000.0, 12400.0, Position.y) * (1.0 - smoothstep(14400.0, 15300.0, Position.y));
float wetness = smoothstep(70.0, 82.5, Position.z) * (1.0 - smoothstep(82.5, 130.0, Position.z));
return 1.0 - 0.22 * east * south * wetness;
'''


def create_materials(editor, tag):
    editor.python(f'''
import unreal
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor()
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib = unreal.MaterialEditingLibrary
unreal._m01_wet_sand_materials = {{}}
for name in {sorted(set(MATERIALS.values()))!r}:
    source = '/Game/GeneratedLocal/Materials/' + name
    temporary = '/Game/GeneratedLocal/M01E462WetSandQA/' + name + '_{tag}'
    assert not assets.does_asset_exist(temporary)
    mat = assets.duplicate_asset(source, temporary)
    assert mat
    base_color = unreal.MaterialProperty.MP_BASE_COLOR
    color = lib.get_material_property_input_node(mat, base_color)
    output_name = lib.get_material_property_input_node_output_name(mat, base_color)
    assert color
    world_position = lib.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1000, 4000)
    gate = lib.create_material_expression(mat, unreal.MaterialExpressionCustom, -750, 4000)
    # Unreal creates an unused unnamed input before the named Position input.
    assert lib.add_custom_input(gate, 'Position') == 1
    gate.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    gate.set_editor_property('code', {COLOR_FACTOR!r})
    assert lib.connect_material_expressions(world_position, '', gate, 'Position')
    tinted = lib.create_material_expression(mat, unreal.MaterialExpressionMultiply, -450, 4000)
    assert lib.connect_material_expressions(color, output_name, tinted, 'A')
    assert lib.connect_material_expressions(gate, '', tinted, 'B')
    assert lib.connect_material_property(tinted, '', base_color)
    errors = lib.recompile_material(mat)
    assert not errors, errors
    unreal._m01_wet_sand_materials[name] = mat
''')


@contextmanager
def assign_tint(editor, use_tint):
    if use_tint:
        editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
actors = {{a.get_actor_label(): a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor)}}
unreal._m01_wet_sand_originals = []
for label, name in {MATERIALS!r}.items():
    c = actors[label].static_mesh_component
    original = c.get_material(0)
    assert original.get_name() == name
    unreal._m01_wet_sand_originals.append((c, original, c.get_editor_property('static_mesh'), c.get_collision_enabled()))
    c.set_material(0, unreal._m01_wet_sand_materials[name])
    assert c.get_material(0) == unreal._m01_wet_sand_materials[name]
''')
    try:
        yield
    finally:
        if use_tint:
            editor.python('''
import unreal
for component, original, asset, collision in unreal._m01_wet_sand_originals:
    assert component.get_editor_property('static_mesh') == asset and component.get_collision_enabled() == collision
    component.set_material(0, original)
del unreal._m01_wet_sand_originals
''')


def set_phase(editor, phase):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime {phase}')
''')


def fixed_views(editor, output, scene, mode):
    main_view = (scene, *motion.VIEWS['e462-east'][1:])
    cameras = [('owner', main_view), ('near', CLOSE_VIEW)] if scene == 'day' else [('owner', main_view)]
    for name, view in cameras:
        prefix = f'{scene}-{mode}-{name}'
        motion.camera_and_waves(editor, output, prefix, view)
        for phase in ([6.,20.,32.] if name == 'owner' else [20.]):
            set_phase(editor, phase)
            time.sleep(2.)
            tag = f'{prefix}-{int(phase):02d}'
            pose = motion.snapshot(editor, output / f'{tag}.json', view, phase)
            motion.capture(editor, pose['world_path'], output / f'{tag}.png')
            print(tag, flush=True)


def collision(editor, destination):
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
player = unreal.GameplayStatics.get_player_character(w,0)
rows=[]
for e,n in {PROBES!r}:
    result = unreal.SystemLibrary.line_trace_single(w,unreal.Vector(e*100,-n*100,900),unreal.Vector(e*100,-n*100,-200),
        unreal.TraceTypeQuery.ECC_VISIBILITY,True,[player],unreal.DrawDebugTrace.NONE,True)
    if not result or not result.to_dict()['blocking_hit']:
        rows.append(None)
        continue
    fields = result.to_dict()
    q,n = fields['location'],fields['impact_normal']
    rows.append(dict(actor=fields['hit_actor'].get_actor_label(),xyz=[q.x/100.,-q.y/100.,q.z/100.],normal_xyz=[n.x,-n.y,n.z]))
with open({str(destination)!r},'x',encoding='utf-8') as f:
    json.dump(dict(vertical=rows), f)
''')
    return json.loads(destination.read_text(encoding='utf-8'))


def walk(editor, output, mode):
    editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w,0)
p.set_actor_enable_collision(True)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
''')
    return movement.run_walks(editor, output, mode, WALK)


def run_mode(editor, output, use_tint):
    mode = 'wet-sand' if use_tint else 'baseline'
    with motion.play(editor, 'day'), assign_tint(editor, use_tint):
        hits = collision(editor, output / f'{mode}-collisions.json')
        fixed_views(editor, output, 'day', mode)
        motion_output = output / f'{mode}-motion'
        motion_output.mkdir()
        motion.camera_and_waves(editor, motion_output, 'e462-east', motion.VIEWS['e462-east'])
        motion.record(editor, motion_output, 'e462-east', 10., 8.)
        record = json.loads((motion_output / 'e462-east.json').read_text(encoding='utf-8'))
        motion.sampled_clip(motion_output / 'e462-east', record['frames'])
        try:
            walks = {'passed': True, 'runs': walk(editor, output, mode)}
        except RuntimeError as error:
            walks = {'passed': False, 'failure': str(error)}
    with motion.play(editor, 'morning'), assign_tint(editor, use_tint):
        fixed_views(editor, output, 'morning', mode)
    return hits, walks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8021)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+', args.run):
        parser.error('Use a unique simple label')
    expected = {'day': motion.EXPECTED_DAY, 'morning': motion.EXPECTED_MORNING}
    preserved = immutable_content(motion.TARGET)
    if motion.hashes(motion.TARGET) != expected:
        raise RuntimeError('Expected the verified Daylight50 maps')
    output = motion.REPORTS / f'm01-e462-wet-sand-{args.run}'
    output.mkdir()
    editor = motion.Editor(motion.TARGET / 'Sanctuary.uproject', args.port)
    create_materials(editor, args.run)
    baseline, base_walks = run_mode(editor, output, False)
    alternative, trial_walks = run_mode(editor, output, True)
    base_valid = [i for i,row in enumerate(baseline['vertical']) if row]
    trial_valid = [i for i,row in enumerate(alternative['vertical']) if row]
    if base_valid != trial_valid or len(base_valid) < 60:
        raise RuntimeError('Collision ground coverage changed or lacks enough samples')
    collision_evidence = daylight.compare_probes(
        {'vertical': [baseline['vertical'][i] for i in base_valid]},
        {'vertical': [alternative['vertical'][i] for i in trial_valid]},
    )
    if motion.hashes(motion.TARGET) != expected or immutable_content(motion.TARGET) != preserved:
        raise RuntimeError('The unsaved comparison changed project files')
    motion.write_json(output / 'complete.json', {'saved_maps': expected, 'editor': editor.identity,
        'collision': collision_evidence, 'probe_sites': len(PROBES), 'walks': {'baseline': base_walks, 'wet_sand': trial_walks},
        'shader': COLOR_FACTOR, 'altered_actors': MATERIALS})


if __name__ == '__main__':
    main()
