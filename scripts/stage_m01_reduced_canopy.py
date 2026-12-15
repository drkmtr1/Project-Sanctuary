"""Save and reopen the reviewed seven-plant trial in its isolated ParkFive clone."""

import argparse

import check_m01_reduced_canopy as reduced
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import snapshot_zone
from stage_m01_fine_sand_exposure import ready


TARGET, OUTPUT = reduced.TARGET, reduced.OUTPUT
route, west, park = reduced.route, reduced.west, reduced.park
PLANT = 'M01 Canopy Density Plant '


def approved(record):
    trial = OUTPUT / 'trial-radeon'
    checked = west.read_json(trial / 'complete.json')
    if checked['maps'] != record['maps'] or len(checked['images']) != 24:
        raise RuntimeError('Expected the matched Radeon review of the exact cloned maps')
    for scene, reference in record['reference'].items():
        trees = {plant['label'] for plant in reference if plant['kind'] == 'tree'}
        contacts = west.read_json(trial / f'{scene}-pawn.json')['approaches']
        if (set(contacts) != trees or any(len(tests) != 4 for tests in contacts.values())
                or checked['ground'][scene]['trace_count'] != 186
                or min(row['route_clearance_m'] for row in reference) < 13.):
            raise RuntimeError(f'Expected terrain, route clearance and native trunk QA for {scene}')
        for view in reduced.TARGET_VIEWS:
            for variant in ('baseline', 'canopy'):
                receipt = west.read_json(trial / f'{scene}-{view}-{variant}-grounded.json')
                if not receipt['grounded']:
                    raise RuntimeError(f'Missing grounded camera evidence at {scene} {view}')


def install(port):
    record = reduced.guard()
    approved(record)
    editor = reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    reduced.density.TARGET = TARGET
    output = OUTPUT / 'installed'
    output.mkdir()
    for scene in ('day', 'morning'):
        ready(lambda: route.load(editor, scene))
        reduced.trial_plants(editor, output, scene, record)
        editor.python(f'''
from pathlib import Path
import unreal
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not levels.is_in_play_in_editor() and world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert levels.save_current_level()
''')
        print(scene, 'seven reviewed plants and four fitted lower-trunk blockers saved', flush=True)
    reduced.guard(saved=True)
    maps = west.hashes(TARGET)
    if any(maps[key] == value for key, value in record['maps'].items()):
        raise RuntimeError('Both copied maps must record the approved planting')
    west.write_json(OUTPUT / 'install.json', dict(editor=editor.identity, maps=maps))


def verify(port):
    record = reduced.guard(saved=True)
    installed = west.read_json(OUTPUT / 'install.json')
    editor = reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    reduced.density.TARGET = TARGET
    if west.hashes(TARGET) != installed['maps'] or editor.identity['processId'] == installed['editor']['processId']:
        raise RuntimeError('Verify in a fresh editor opened on the exact saved clone')
    output = OUTPUT / 'reopened'
    output.mkdir()
    baseline = park.OUTPUT / 'reopened'
    results, cameras = {}, {}
    for scene in ('day', 'morning'):
        ready(lambda: route.load(editor, scene))
        snapshot = ready(lambda: route.snapshot(editor, scene, output / f'{scene}-scene.json'))
        added = {actor['label'] for actor in snapshot['meshes'] if actor['label'].startswith(PLANT)}
        snapshot['meshes'] = [actor for actor in snapshot['meshes'] if actor['label'] not in added]
        reference = record['reference'][scene]
        if (added != {plant['label'] for plant in reference}
                or snapshot != west.read_json(baseline / f'{scene}-scene.json')
                or ready(lambda: reduced.central.read_exposure(editor, output / f'{scene}-volume.json'))
                != west.read_json(baseline / f'{scene}-volume.json')):
            raise RuntimeError(f'Existing mesh, lighting or exposure state changed in {scene}')
        cameras[scene] = ready(lambda: reduced.plan_cameras(editor, output / f'{scene}-cameras.json'))
        cameras[scene].pop('west-sea')
        inventory = OUTPUT / 'installed' / f'{scene}-plants.json'
        contact = output / f'{scene}-pawn.json'
        with play_current(editor):
            if snapshot_zone(editor, output / f'{scene}-water.json') != west.read_json(baseline / f'{scene}-water.json'):
                raise RuntimeError(f'Existing runtime water state changed in {scene}')
            ready(lambda: reduced.density.script(editor, 'verify', str(inventory), str(contact)))
            ready(lambda: collision_traces(editor, output / f'{scene}-collision.json', route.probe_plan()))
        ground = route.compare_probes(west.read_json(baseline / f'{scene}-collision.json'),
                                      west.read_json(output / f'{scene}-collision.json'))
        results[scene] = dict(ground=ground, contacts=west.read_json(contact))
        print(scene, 'unchanged ground and water, four native lower-trunk blockers confirmed', flush=True)
    reduced.guard(saved=True)
    if west.hashes(TARGET) != installed['maps'] or cameras['day'] != cameras['morning']:
        raise RuntimeError('The saved maps changed during verification or have different camera ground plans')
    west.write_json(OUTPUT / 'reopen.json', dict(editor=editor.identity, maps=installed['maps'],
                                               cameras=cameras, verified=results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'verify'))
    parser.add_argument('--port', type=int, default=8021)
    args = parser.parse_args()
    {'install': install, 'verify': verify}[args.action](args.port)
