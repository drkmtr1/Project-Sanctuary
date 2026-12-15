"""Save the verified central root correction in a separate CanopyNorth clone."""

import argparse
import shutil

import check_m01_central_root as trial
import check_m01_packaged_park_planting as packaged_views
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import snapshot_zone


ROOT, SOURCE = trial.ROOT, trial.SOURCE
NAME = 'FallRecoveryTrialM01CanopyRoot8'
TARGET = ROOT / '.local' / NAME
BACKUP = ROOT / '.local/backups/m01-canopy-root8-before'
OUTPUT = trial.route.REPORTS / 'm01-canopy-root8-saved'
route, west, central, reduced = trial.route, trial.west, trial.central, trial.reduced
ready = trial.ready
PAIR = trial.OUTPUT / 'paired'
TREE = 'M01 Canopy Density Plant central tree 2'


def clone():
    trial.packaged.require_identity()
    baseline = west.read_json(reduced.OUTPUT / 'reopen.json')
    reviewed = west.read_json(PAIR / 'complete.json')
    if baseline['maps'] != reviewed['maps'] or west.hashes(SOURCE) != reviewed['maps']:
        raise RuntimeError('The saved CanopyNorth source differs from the root trial inputs')
    for item in reviewed['results'].values():
        if item['selected_cm'] != 8. or item['ground']['adjusted']['trace_count'] != 186:
            raise RuntimeError('Expected the verified 8 cm adjustment and terrain controls')
    if (TARGET.parent.resolve() != (ROOT / '.local').resolve()
            or BACKUP.parent.parent.resolve() != TARGET.parent.resolve()
            or any(path.exists() for path in (TARGET, BACKUP, OUTPUT))):
        raise RuntimeError('Use a fresh workspace-contained clone, exact backups and receipt directory')
    for path in (TARGET, BACKUP, OUTPUT):
        path.mkdir(parents=True)
    files = central.files(SOURCE)
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Config', 'Content', 'Build', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for path in route.MAPS.values():
        backup = BACKUP / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / path, backup)
    if central.files(TARGET) != files or west.hashes(BACKUP) != baseline['maps']:
        raise RuntimeError('The isolated clone or exact backup differs from its source')
    west.write_json(OUTPUT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), backup=str(BACKUP),
        maps=baseline['maps'], files=files))


def guard(require_original=False):
    record = west.read_json(OUTPUT / 'clone.json')
    current = central.files(TARGET)
    for scene, path in route.MAPS.items():
        if path.as_posix() not in current:
            raise RuntimeError(f'Missing saved {scene} map')
        if not require_original:
            current[path.as_posix()] = record['maps'][scene]
    if (record['source'] != str(SOURCE) or record['target'] != str(TARGET) or record['backup'] != str(BACKUP)
            or central.files(SOURCE) != record['files'] or current != record['files']
            or west.hashes(BACKUP) != record['maps']):
        raise RuntimeError('A protected source file, exact backup or isolated non-map asset changed')
    return record


def install(port):
    record = guard(require_original=True)
    editor = reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    trial.TARGET = TARGET
    output = OUTPUT / 'installed'
    output.mkdir()
    for scene in trial.SCENES:
        ready(lambda: route.load(editor, scene))
        previous = reduced.OUTPUT / 'installed' / f'{scene}-plants.json'
        proposed = PAIR / scene / 'diagnostic.json'
        installed = output / f'{scene}-plants.json'
        ready(lambda: trial.call(editor, 'apply', str(previous), str(proposed), str(installed)))
        if west.read_json(installed) != west.read_json(PAIR / scene / 'adjusted-plants.json'):
            raise RuntimeError(f'The exact verified visual and collider shift did not reproduce in {scene}')
        editor.python(f'''
import unreal
from pathlib import Path
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not levels.is_in_play_in_editor() and world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert levels.save_current_level()
''')
        print(scene, 'saved the measured tree and lower capsule placement', flush=True)
    guard()
    maps = west.hashes(TARGET)
    if any(maps[key] == sha for key, sha in record['maps'].items()):
        raise RuntimeError('Both copied maps must contain the saved root correction')
    west.write_json(OUTPUT / 'install.json', dict(editor=editor.identity, maps=maps))


def verify(port):
    guard()
    installed = west.read_json(OUTPUT / 'install.json')
    editor = reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    reduced.density.TARGET = TARGET
    if editor.identity['processId'] == installed['editor']['processId'] or west.hashes(TARGET) != installed['maps']:
        raise RuntimeError('Expected the saved root maps in a freshly started isolated editor')
    report = OUTPUT / 'reopened'
    report.mkdir()
    baseline = reduced.OUTPUT / 'reopened'
    outcome = {}
    for scene in trial.SCENES:
        ready(lambda: route.load(editor, scene))
        ref = west.read_json(baseline / f'{scene}-scene.json')
        actual = ready(lambda: route.snapshot(editor, scene, report / f'{scene}-scene.json'))
        tree, = (item for item in actual['meshes'] if item['label'] == TREE)
        earlier, = (item for item in ref['meshes'] if item['label'] == TREE)
        shift = [new-old for new, old in zip(tree['position'], earlier['position'])]
        tree['position'] = earlier['position']
        if (abs(shift[0]) > .01 or abs(shift[1]) > .01 or abs(shift[2] + 8.) > .02
                or ref != actual
                or ready(lambda: central.read_exposure(editor, report / f'{scene}-volume.json'))
                != west.read_json(baseline / f'{scene}-volume.json')):
            raise RuntimeError(f'Reopened unrelated scene state or root placement differs in {scene}')
        actor_inventory = OUTPUT / 'installed' / f'{scene}-plants.json'
        pawn = report / f'{scene}-pawn.json'
        contact = report / f'{scene}-collision.json'
        with play_current(editor):
            if snapshot_zone(editor, report / f'{scene}-water.json') != west.read_json(baseline / f'{scene}-water.json'):
                raise RuntimeError(f'Existing runtime water state changed in {scene}')
            ready(lambda: reduced.density.script(editor, 'verify', str(actor_inventory), str(pawn)))
            ready(lambda: collision_traces(editor, contact, route.probe_plan()))
        ground = route.compare_probes(west.read_json(baseline / f'{scene}-collision.json'), west.read_json(contact))
        outcome[scene] = dict(translation_cm=shift, ground=ground, pawn=west.read_json(pawn))
        print(scene, 'reopened exact root shift and confirmed four tree blockers', flush=True)
    guard()
    if west.hashes(TARGET) != installed['maps']:
        raise RuntimeError('Verification modified a saved map')
    west.write_json(OUTPUT / 'reopen.json', dict(editor=editor.identity, maps=installed['maps'], checked=outcome))


def package_views():
    guard()
    trial.packaged.require_identity()
    reopened = west.read_json(OUTPUT / 'reopen.json')
    packages = {'baseline': trial.packaged.PACKAGES['candidate'],
                'root8': ROOT / f'.local/package-{NAME}/Windows'}
    native = packaged_views.native
    digest = reduced.park.digest
    archives = {mode: native.pak_hashes(path) for mode, path in packages.items()}
    if (west.hashes(TARGET) != reopened['maps'] or archives['baseline'] == archives['root8']
            or any(digest(path / native.BINARY) != digest(TARGET / reduced.GAME) for path in packages.values())):
        raise RuntimeError('Expected the verified Root8 maps and distinct package on the shared native binary')
    output = OUTPUT / 'package-views'
    output.mkdir()
    reviewed = west.read_json(PAIR / 'complete.json')
    result = {}
    for scene in trial.SCENES:
        plan = {name: pose for name, pose in reviewed['results'][scene]['matched_views'].items()
                if name in ('root-face', 'root-angle')}
        matched = {}
        for mode, package in packages.items():
            directory = output / f'{scene}-{mode}'
            matched[mode] = packaged_views.views(directory, scene, plan, package)
            for name in plan:
                shutil.copy2(directory / f'{name}.png', output / f'{scene}-{name}-{mode}.png')
        for name in plan:
            a, b = (matched[mode][name] for mode in packages)
            if max(abs(a[key] - b[key]) for key in ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov')) > .02:
                raise RuntimeError(f'The matched grounded view changed at {scene} {name}')
        reduced.panels(output, scene, tuple(plan), packages, 640)
        result[scene] = matched
        print(scene, 'paired grounded packaged root views confirmed', flush=True)
    west.write_json(output / 'complete.json', dict(maps=reopened['maps'], archives=archives, matched=result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'install', 'verify', 'package-views'))
    parser.add_argument('--port', type=int, default=8021)
    args = parser.parse_args()
    if args.action == 'clone':
        clone()
    elif args.action == 'package-views':
        package_views()
    else:
        {'install': install, 'verify': verify}[args.action](args.port)
