"""Measure and trial a rigid, local root adjustment with fitted Unreal collision."""

import json
import math
from pathlib import Path
import runpy

import unreal


ROOT = Path(__file__).resolve().parent
CANOPY = runpy.run_path(str(ROOT / 'trial_m01_canopy_density.py'))
TRUNKS = CANOPY['TRUNKS']
PLANT = CANOPY['PLANT'] + 'central tree 2'
LOWERS_CM = (4., 6., 8., 10., 12.)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, data):
    with Path(path).open('x', encoding='utf-8') as output:
        json.dump(data, output, indent=2)


def state(project, inventory):
    CANOPY['require_project'](project, False)
    world, actors = TRUNKS['world_and_actors'](False)
    row, = (item for item in read(inventory)['plants'] if item['label'] == PLANT)
    tree, = (actor for actor in actors if actor.get_actor_label() == PLANT)
    blocker, = (actor for actor in actors if actor.get_actor_label() == row['trunk'])
    if (abs(row['e'] + 58.) > .001 or abs(row['n'] - 120.) > .001 or row['source_class'] != 1
            or row['fraction_classed'] != 1. or row['park_clearance_m'] < 12.
            or tree.static_mesh_component.static_mesh.get_path_name() != row['asset']
            or tree.get_actor_enable_collision()):
        raise RuntimeError('Expected the exact approved CanopyNorth tree and supported footprint')
    return world, actors, tree, blocker, row


def coordinates(row):
    return row['e'] * 100., -row['n'] * 100., row['ground_m'] * 100.


def position(tree, row, offset):
    x, y, _ = coordinates(row)
    previous = tree.get_actor_location()
    center, extent = tree.get_actor_bounds(False)
    delta = row['base_m'] * 100. - offset - (center.z - extent.z)
    if max(abs(previous.x - x), abs(previous.y - y)) > .015:
        raise RuntimeError('Moving the horizontally supported footprint is outside this trial')
    if not tree.set_actor_location(unreal.Vector(x, y, previous.z + delta), False, True):
        raise RuntimeError('The rigid root translation failed')
    center, extent = tree.get_actor_bounds(False)
    return (center.z - extent.z) / 100.


def surface_samples(world, actors, tree, blocker, row):
    x, y, z = coordinates(row)
    ground = {}
    for dx in range(-80, 81, 4):
        for dy in range(-80, 81, 4):
            if dx*dx + dy*dy <= 80*80:
                hit = TRUNKS['trace'](world, unreal.Vector(x+dx, y+dy, 1350.),
                                      unreal.Vector(x+dx, y+dy, -250.), [blocker], True)
                if hit and hit['hit_actor'].get_actor_label() == row['ground_actor']:
                    ground[dx, dy] = hit['impact_point'].z
    if len(ground) < 1200 or abs(ground[0, 0] - z) > .015:
        raise RuntimeError(f'Insufficient supported native terrain beneath the root: {len(ground)} cells, {ground.get((0, 0))}')
    ignore = [actor for actor in actors if actor != tree]
    component = tree.static_mesh_component
    result = []
    tree.set_actor_enable_collision(True)
    component.set_collision_profile_name('BlockAll')
    component.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
    try:
        for (dx, dy), ground_z in ground.items():
            hit = TRUNKS['trace'](world, unreal.Vector(x+dx, y+dy, z+110.), unreal.Vector(x+dx, y+dy, z-60.),
                                  ignore, True)
            if hit and hit['hit_actor'] == tree:
                result.append(dict(e_cm=dx, south_cm=dy, terrain_cm=ground_z,
                                   height_cm=hit['impact_point'].z - ground_z))
    finally:
        component.set_collision_profile_name('NoCollision')
        tree.set_actor_enable_collision(False)
    return result


def translated_fit(world, actors, tree, row, offset):
    x, y, z = coordinates(row)
    original = row['fit']
    section_heights = [height for height in (9., 26., 47., 68., 90.)
                       if original['start_cm'][2] - .03 <= z + height <= original['end_cm'][2] + .03]
    if len(section_heights) != original['sections'] or min(section_heights) <= offset:
        return None
    ignore = [actor for actor in actors if actor != tree]
    component = tree.static_mesh_component
    tree.set_actor_enable_collision(True)
    component.set_collision_profile_name('BlockAll')
    component.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
    try:
        measured = TRUNKS['fit']([TRUNKS['slice_surface'](world, tree, x, y, z + height - offset, ignore)
                                 for height in section_heights])
    finally:
        component.set_collision_profile_name('NoCollision')
        tree.set_actor_enable_collision(False)
    shifted = {**original}
    for end in ('start_cm', 'end_cm'):
        a, b, c = original[end]
        shifted[end] = [a, b, c - offset]
        if max(abs(p-q) for p, q in zip(shifted[end], measured[end])) > .08:
            raise RuntimeError('Trunk cross sections drifted from the expected rigid translation')
    if any(abs(shifted[key] - measured[key]) > .08 for key in ('radius_cm', 'max_radial_padding_cm')):
        raise RuntimeError('The translated collision no longer fits the render triangles')
    shifted['sample_top_above_ground_cm'] -= offset
    shifted['actual_collider_top_cm'] -= offset
    return shifted


def root_residual(actual, tab):
    previous = {(sample['e_cm'], sample['south_cm']) for sample in tab}
    return [sample for sample in actual if (sample['e_cm'], sample['south_cm']) in previous
            and .75 <= sample['height_cm'] <= 18.]


def candidate_fits(world, actors, tree, blocker, row, samples):
    tab = [sample for sample in samples if 36. <= math.hypot(sample['e_cm'], sample['south_cm']) <= 80.
           and .75 <= sample['height_cm'] <= 18.]
    stem = [sample for sample in samples if math.hypot(sample['e_cm'], sample['south_cm']) <= 16.
            and sample['height_cm'] >= 45.]
    if len(tab) < 8:
        raise RuntimeError(f'The low root surface has insufficient sampled support: {len(tab)} cells')
    results = []
    try:
        for offset in LOWERS_CM:
            position(tree, row, offset)
            fit = translated_fit(world, actors, tree, row, offset)
            residual = root_residual(surface_samples(world, actors, tree, blocker, row), tab) if fit else []
            peak = max((sample['height_cm'] for sample in residual), default=0.)
            accepted = bool(fit and fit['actual_collider_top_cm'] >= 60.
                            and len(residual) <= .10 * len(tab) and peak <= 2.)
            results.append(dict(offset_cm=offset, residual=residual, peak_residual_cm=peak,
                                fit=fit, acceptable=accepted))
    finally:
        position(tree, row, 0.)
    return results, tab, len(stem)


def camera_plan(world, row):
    poses = {}
    for name, e, n in (('root-face', -56., 116.), ('root-angle', -59., 116.)):
        hit = CANOPY['surface'](world, e * 100., -n * 100.)
        if not hit or hit['hit_actor'].get_actor_label() != row['ground_actor'] or hit['impact_normal'].z < .8:
            raise RuntimeError(f'Grounded camera at {name} is outside the accepted slope')
        distance = math.hypot(row['e'] - e, row['n'] - n)
        feet = hit['impact_point'].z / 100.
        heading = math.degrees(math.atan2(row['e'] - e, row['n'] - n)) % 360.
        pitch = math.degrees(math.atan2(row['ground_m'] + .58 - (feet + 1.65369), distance))
        poses[name] = [e, n, feet, heading, pitch]
    return poses


def diagnose(project, inventory, output):
    world, actors, tree, blocker, row = state(project, inventory)
    center, extent = tree.get_actor_bounds(False)
    if abs(center.z - extent.z - row['base_m'] * 100.) > .02:
        raise RuntimeError('Start from the original saved tree placement')
    surface = surface_samples(world, actors, tree, blocker, row)
    trials, tab, stem = candidate_fits(world, actors, tree, blocker, row, surface)
    selected = next((trial['offset_cm'] for trial in trials if trial['acceptable']), None)
    write(output, dict(selected_cm=selected, trials=trials, baseline=row, root_cells=tab,
                       trunk_cells=stem, surface=surface, camera_plan=camera_plan(world, row)))


def replace_blocker(blocker, label, fit):
    api = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not api.destroy_actor(blocker):
        raise RuntimeError('Failed to replace the isolated temporary capsule')
    TRUNKS['apply_capsule'](api, label, fit)


def apply(project, inventory, diagnostic, output):
    world, actors, tree, blocker, row = state(project, inventory)
    data = read(diagnostic)
    if row != data['baseline'] or data['selected_cm'] not in LOWERS_CM:
        raise RuntimeError('Missing a previously measured acceptable placement')
    chosen, = (item for item in data['trials'] if item['offset_cm'] == data['selected_cm'])
    if not chosen['acceptable']:
        raise RuntimeError('The selected fit did not pass the placement constraints')
    lowered = position(tree, row, data['selected_cm'])
    actual = surface_samples(world, actors, tree, blocker, row)
    residual = root_residual(actual, data['root_cells'])
    if ([(item['e_cm'], item['south_cm']) for item in residual]
            != [(item['e_cm'], item['south_cm']) for item in chosen['residual']]):
        position(tree, row, 0.)
        raise RuntimeError('The actual reseating did not reproduce the measured root scan')
    replace_blocker(blocker, row['trunk'], chosen['fit'])
    result = read(inventory)
    for item in result['plants']:
        if item['label'] == PLANT:
            item.update(base_m=lowered, fit=chosen['fit'])
    write(output, result)


def restore(project, inventory, diagnostic):
    _, _, tree, blocker, row = state(project, inventory)
    if read(diagnostic)['baseline'] != row:
        raise RuntimeError('The exact original actor reference is required')
    position(tree, row, 0.)
    replace_blocker(blocker, row['trunk'], row['fit'])
