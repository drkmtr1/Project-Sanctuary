"""Assess one central tree root in an exact disposable copy of CanopyNorth."""

import argparse
import re
import shutil

import check_m01_packaged_reduced_canopy as packaged
import check_m01_reduced_canopy as reduced
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import frame
from stage_m01_fine_sand_exposure import ready


ROOT, SOURCE = reduced.ROOT, reduced.TARGET
TARGET = ROOT / '.local/CanopyCentralRootQA'
OUTPUT = reduced.route.REPORTS / 'm01-canopy-central-root'
SCRIPT = ROOT / 'unreal/trial_m01_central_root.py'
route, west, central = reduced.route, reduced.west, reduced.central
SCENES = ('day', 'morning')


def clone():
    packaged.require_identity()
    record = west.read_json(reduced.OUTPUT / 'reopen.json')
    files = central.files(SOURCE)
    if TARGET.parent.resolve() != (ROOT / '.local').resolve() or TARGET.exists() or OUTPUT.exists():
        raise RuntimeError('Use a new isolated test copy and report directory')
    OUTPUT.mkdir()
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Config', 'Content', 'Build', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    if central.files(TARGET) != files or west.hashes(TARGET) != record['maps']:
        raise RuntimeError('The disposable copy differs from the saved canopy source')
    west.write_json(OUTPUT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), files=files, maps=record['maps']))


def guard():
    manifest = west.read_json(OUTPUT / 'clone.json')
    if (manifest['source'] != str(SOURCE) or manifest['target'] != str(TARGET)
            or any(central.files(project) != manifest['files'] for project in (SOURCE, TARGET))):
        raise RuntimeError('A protected saved asset changed')
    packaged.require_identity()
    return manifest


def call(editor, action, *arguments):
    editor.python(f'import runpy; trial=runpy.run_path({str(SCRIPT)!r}); '
                  f'trial[{action!r}](*{[str(TARGET), *arguments]!r})')


def test(port, name):
    manifest = guard()
    run = OUTPUT / name
    run.mkdir()
    editor = reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    reduced.density.TARGET = TARGET
    result = {}
    for scene in SCENES:
        target = run / scene
        target.mkdir()
        ready(lambda: route.load(editor, scene))
        reviewed = reduced.OUTPUT / 'installed' / f'{scene}-plants.json'
        diagnostic = target / 'diagnostic.json'
        ready(lambda: call(editor, 'diagnose', str(reviewed), str(diagnostic)))
        tested = west.read_json(diagnostic)
        source = reduced.OUTPUT / 'reopened' / f'{scene}-cameras.json'
        views = {'central-close': west.read_json(source)['central-close']}
        views.update(tested['camera_plan'])
        checks, snapshots = {}, {}
        for mode in ('baseline', 'adjusted'):
            if mode == 'adjusted':
                if tested['selected_cm'] is None:
                    continue
                updated = target / 'adjusted-plants.json'
                ready(lambda: call(editor, 'apply', str(reviewed), str(diagnostic), str(updated)))
                inventory = updated
            else:
                inventory = reviewed
            ground = target / f'{mode}-ground.json'
            pawn = target / f'{mode}-pawn.json'
            frames = {}
            with play_current(editor):
                ready(lambda: reduced.density.script(editor, 'verify', str(inventory), str(pawn)))
                ready(lambda: collision_traces(editor, ground, route.probe_plan()))
                for name, pose in views.items():
                    tag = f'{scene}-{name}-{mode}'
                    actual = reduced.place_grounded(editor, scene, pose, target / f'{tag}-grounded.json')
                    frames[name] = frame(editor, target, tag, actual)['snapshot']
            reference = reduced.OUTPUT / 'reopened' / f'{scene}-collision.json'
            checks[mode] = route.compare_probes(west.read_json(reference), west.read_json(ground))
            snapshots[mode] = frames
            print(scene, mode, len(frames), 'grounded views and native capsule sweeps', flush=True)
        if 'adjusted' in snapshots:
            for name, a in snapshots['baseline'].items():
                b = snapshots['adjusted'][name]
                if (max(abs(x-y) for x,y in zip(a['camera'], b['camera'])) > .003
                        or any(a[key] != b[key] for key in ('waves', 'sun_pitch', 'material', 'sun_cast_shadows'))):
                    raise RuntimeError(f'Matched view changed at {scene} {name}')
            reduced.panels(target, scene, tuple(views), ('baseline', 'adjusted'), 640)
            ready(lambda: call(editor, 'restore', str(reviewed), str(diagnostic)))
        ready(lambda: route.load(editor, scene))
        result[scene] = dict(selected_cm=tested['selected_cm'], ground=checks, matched_views=views)
    guard()
    if result['day']['selected_cm'] != result['morning']['selected_cm']:
        raise RuntimeError('The two maps produced different placement outcomes')
    west.write_json(run / 'complete.json', dict(editor=editor.identity, maps=manifest['maps'], results=result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'test'))
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if args.action == 'clone':
        clone()
    else:
        if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
            parser.error('Use a fresh simple run label')
        test(args.port, args.run)
