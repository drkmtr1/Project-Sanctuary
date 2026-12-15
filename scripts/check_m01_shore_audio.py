"""Evaluate a source-guided native surf capsule in an isolated Root8 derivative."""

import argparse
import csv
import datetime as dt
import math
from pathlib import Path
import re
import shutil
import subprocess
import time

import numpy as np

import check_m01_packaged_pale_carbonate_sand as native
import stage_m01_central_root as root
from analyze_m01_central_shore_transition import image


ROOT, SOURCE, route, west, central = root.ROOT, root.TARGET, root.route, root.west, root.central
NAME = 'FallRecoveryTrialM01CanopyRoot8Surf'
TARGET = ROOT / '.local' / NAME
OUTPUT = route.REPORTS / 'm01-shore-distance-audio'
PLAN = OUTPUT / 'shoreline.json'
SCRIPT = ROOT / 'unreal/trial_m01_shore_audio.py'
GUIDE = ROOT / 'data/derived/m01_finesand_central_shore_transition'
ARCHIVES = {mode: ROOT / f'.local/package-{name}/Windows'
            for mode, name in (('baseline', root.NAME), ('candidate', NAME))}
SCENES = ('day', 'morning')
PHASES = ('near', 'mid', 'inland')
TIMESTAMP = r'\[(\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.\d\d:\d+)\]'
METER = ROOT / 'scripts/measure-m01-audio-session.ps1'
COOKED_LOOP = Path('Saved/Cooked/Windows/Sanctuary/Content/ThirdPartyLocal/Commons')


def outline():
    manifest = west.read_json(GUIDE / 'manifest.json')
    png = GUIDE / 'central_shore.png'
    if root.reduced.park.digest(png) != manifest['sha256']:
        raise RuntimeError('The measured central shoreline guide has changed')
    w, _, _, n = manifest['bounds_east_north_m']
    width, height = manifest['size_px']
    scale = manifest['texel_size_m']
    pixels = image(png, width, height)
    rows, cols = np.nonzero(pixels[:, :, 2] > 18)
    east, north = w + (cols + .5) * scale, n - (rows + .5) * scale
    samples = []
    for e in np.arange(-107.5, 353., 20.):
        # Select the contiguous open-coast branch, away from the inland stream crossing the western guide.
        seed_n = 183. - .58 * (e + 107.5)
        branch = north[(abs(east - e) < 2.5) & (abs(north - seed_n) < 35.)]
        if len(branch) < 15 or np.ptp(np.percentile(branch, (10, 90))) > 7.:
            raise RuntimeError(f'Open-coast guide loses connected support near E{e}')
        samples.append([float(e), float(np.median(branch))])
    points = np.array(samples)
    mean = points.mean(axis=0)
    _, _, axes = np.linalg.svd(points - mean)
    axis = axes[0] * np.sign(axes[0, 0])
    along = (points - mean) @ axis
    residual = np.linalg.norm(points - (mean + along[:, None] * axis), axis=1)
    radius = math.ceil(float(residual.max())) + 8.
    center = mean + axis * (along.min() + along.max()) / 2.
    half = (along.max() - along.min()) / 2.
    if not (220. < half < 300. and 10. <= radius <= 32.):
        raise RuntimeError('The shore fit is too curved or too short for this one-capsule trial')
    return dict(guide_sha=manifest['sha256'], line=samples, axis=axis.tolist(), center=center.tolist(),
                max_fit_error_m=float(residual.max()), radius_m=radius, centerline_half_length_m=float(half),
                total_half_length_m=float(half + radius), falloff_m=62., floor_db=-21.)


def clone():
    root.guard()
    record = west.read_json(root.OUTPUT / 'reopen.json')
    if (west.hashes(SOURCE) != record['maps'] or TARGET.parent.resolve() != (ROOT / '.local').resolve()
            or TARGET.exists() or OUTPUT.exists()):
        raise RuntimeError('Expected fresh isolated surf copy of the verified saved Root8 maps')
    plan = outline()
    OUTPUT.mkdir()
    TARGET.mkdir()
    files = central.files(SOURCE)
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Config', 'Content', 'Build', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    if central.files(TARGET) != files:
        raise RuntimeError('The fresh audio copy differs from the verified saved source')
    west.write_json(PLAN, plan)
    west.write_json(OUTPUT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), maps=record['maps'], files=files))


def guard(fresh=False):
    record = west.read_json(OUTPUT / 'clone.json')
    saved = central.files(TARGET)
    if not fresh:
        for scene, path in route.MAPS.items():
            if path.as_posix() not in saved:
                raise RuntimeError(f'The {scene} map is missing')
            saved[path.as_posix()] = record['maps'][scene]
    if (record['source'] != str(SOURCE) or record['target'] != str(TARGET)
            or central.files(SOURCE) != record['files'] or saved != record['files']):
        raise RuntimeError('A protected source file or non-map candidate asset changed')
    return record


def call(editor, action, *args):
    root.ready(lambda: editor.python(f'import runpy; audio=runpy.run_path({str(SCRIPT)!r}); '
                                    f'audio[{action!r}](*{[str(TARGET),str(PLAN),*args]!r})'))


def maps(port, install):
    record = guard(fresh=install)
    editor = root.reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    receipt = OUTPUT / ('install.json' if install else 'reopen.json')
    if not install:
        written = west.read_json(OUTPUT / 'install.json')
        if west.hashes(TARGET) != written['maps'] or written['editor']['processId'] == editor.identity['processId']:
            raise RuntimeError('Use a fresh editor to reopen the saved audio test maps')
    current = {}
    for scene in SCENES:
        root.ready(lambda: route.load(editor, scene))
        if install:
            call(editor, 'apply')
        path = OUTPUT / (f'{scene}-initial.json' if install else f'{scene}-reopened.json')
        call(editor, 'inspect', str(path))
        values = west.read_json(path)
        current[scene] = values['case']
        if install:
            editor.python(f'''
import unreal
from pathlib import Path
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not levels.is_in_play_in_editor() and world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert levels.save_current_level()
''')
        elif values != west.read_json(OUTPUT / f'{scene}-initial.json'):
            raise RuntimeError('Sound gain and grounded sample points changed after reopening')
        print(scene, current[scene], flush=True)
    guard()
    saved = west.hashes(TARGET)
    if any(saved[scene] == record['maps'][scene] for scene in SCENES) or current['day'] != current['morning']:
        raise RuntimeError('Both maps must contain identical, newly verified audio settings')
    west.write_json(receipt, dict(editor=editor.identity, maps=saved, test_cases=current))


def session_folder(mode, scene, ignore_unfocused_game_gain):
    suffix = '-qa-gain' if ignore_unfocused_game_gain else ''
    scene_suffix = '-morning' if scene == 'morning' else ''
    return OUTPUT / f'listen-{mode}{scene_suffix}{suffix}'


def launch(mode, scene, ignore_unfocused_game_gain, delay):
    guard()
    case = west.read_json(OUTPUT / 'reopen.json')
    if west.hashes(TARGET) != case['maps']:
        raise RuntimeError('Expected the reopened audio maps')
    archives = {kind: native.pak_hashes(package) for kind, package in ARCHIVES.items()}
    if not all(archives.values()) or archives['baseline'] == archives['candidate']:
        raise RuntimeError('Separate cooked baseline and attenuation archives are required')
    loops = [{file.name: root.reduced.park.digest(file) for file in (project / COOKED_LOOP).glob('SeaWaves_Loop.*')}
             for project in (SOURCE, TARGET)]
    if not loops[0] or loops[0] != loops[1]:
        raise RuntimeError('The baseline and trial must cook the same credited audio bytes')
    package = ARCHIVES[mode]
    binary = package / native.BINARY
    if (root.reduced.park.digest(binary) != root.reduced.park.digest(SOURCE / root.reduced.GAME)
            or root.reduced.park.digest(binary.parent / 'CREDITS.md') != root.reduced.park.digest(native.CREDITS)):
        raise RuntimeError('The native package executable or credits differ')
    output = session_folder(mode, scene, ignore_unfocused_game_gain)
    output.mkdir()
    views = output / 'views.csv'
    with views.open('x', encoding='ascii', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['SANCTUARY_VISUAL_V1'])
        for phase in PHASES:
            pose = case['test_cases'][scene][phase]
            for index in range(8):
                writer.writerow([f'{phase}-{index}', pose['e'], pose['n'], pose['feet'], 358., -9.])
    log = output / 'capture.log'
    args = [str(binary), route.LEVELS[scene], *native.RENDER, '-unattended', '-NoSplash', '-NoTraceServer',
            '-UDPMESSAGING_TRANSPORT_ENABLE=0', f'-UserDir={output.as_posix()}/user/', f'-ABSLOG={log}',
            f'-SanctuaryBeachVisualAudit={views}', f'-SanctuaryBeachVisualOutput={output}']
    if scene == 'morning':
        args.append('-SanctuarySandVisualMorning')
    if ignore_unfocused_game_gain:
        args.append('-ExecCmds=au.DisableAppVolume 1')
    print(f'{scene} {mode}: scheduled standalone run in {delay:.0f}s', flush=True)
    time.sleep(delay)
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    with subprocess.Popen(args, cwd=binary.parent) as game:
        observed = output / 'peaks.csv'
        meter = subprocess.run(['pwsh.exe', '-NoProfile', '-NonInteractive', '-File', str(METER),
                                '-GameProcessId', str(game.pid), '-OutputPath', str(observed)],
                               capture_output=True, text=True, timeout=130)
        (output / 'meter.log').write_text(meter.stdout + meter.stderr, encoding='utf-8')
        exit_code = game.wait(timeout=125)
    log_text = log.read_text(encoding='utf-8', errors='replace')
    positions = re.findall(r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)', log_text)
    if (exit_code or positions != [f'{phase}-{index}' for phase in PHASES for index in range(8)]
            or 'LogSanctuaryBeachVisualAudit: Display: PASS:' not in log_text
            or 'Using Audio Hardware Device' not in log_text):
        raise RuntimeError(f'Native grounded audio-enabled session failed: {log}')
    if ignore_unfocused_game_gain and not re.search(r'au\.DisableAppVolume\s*=\s*"?1\b', log_text):
        raise RuntimeError(f'The ephemeral Unreal audio QA override was not logged: {log}')
    west.write_json(output / 'run.json', dict(launch_utc=started, exit_code=exit_code, pid=game.pid,
                    package=str(package), scene=scene, ignore_unfocused_game_gain=ignore_unfocused_game_gain,
                    arguments=args, archives=archives[mode], meter_exit_code=meter.returncode))
    if meter.returncode:
        raise RuntimeError(f'Windows session telemetry failed: {output / "meter.log"}')
    summarize(output)


def summarize(folder):
    launched = west.read_json(folder / 'run.json')
    log = (folder / 'capture.log').read_text(encoding='utf-8', errors='replace')
    stamps = {name: dt.datetime.strptime(value, '%Y.%m.%d-%H.%M.%S:%f').replace(tzinfo=dt.timezone.utc)
              for value, name in re.findall(TIMESTAMP + r'.*?LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)', log)}
    with (folder / 'peaks.csv').open(newline='', encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle))
    if not rows or {int(row['pid']) for row in rows} != {launched['pid']}:
        raise RuntimeError('The meter results must belong to the exact standalone game process')
    samples = [(dt.datetime.fromisoformat(row['utc']), float(row['session_peak'])) for row in rows]

    def measure(a, b):
        values = np.array([peak for instant, peak in samples if a <= instant <= b])
        if len(values) < 220 or np.count_nonzero(values) < .85 * len(values):
            raise RuntimeError('The Windows peak stream lacks enough nonzero samples during the checked phase')
        db = 20. * np.log10(np.maximum(values, 1e-8))
        return dict(seconds=(b-a).total_seconds(), samples=len(values), median_peak_dbfs=float(np.median(db)),
                    p95_peak_dbfs=float(np.percentile(db,95)), max_peak_dbfs=float(db.max()))

    windows = {phase: measure(stamps[f'{phase}-1'], stamps[f'{phase}-7']) for phase in PHASES}
    west.write_json(folder / 'audio.json', dict(windows=windows, meter='per-process peak readings, no waveform'))
    print(folder.name, windows, flush=True)


def compare_qa_sessions():
    expected = west.read_json(OUTPUT / 'reopen.json')['test_cases']
    results = {}
    identities = {}
    for scene in SCENES:
        mode_data = {}
        for mode in ARCHIVES:
            folder = session_folder(mode, scene, True)
            run = west.read_json(folder / 'run.json')
            identity = run['archives']
            if (run['exit_code'] or run['meter_exit_code'] or run['scene'] != scene
                    or not run['ignore_unfocused_game_gain'] or identities.setdefault(mode, identity) != identity):
                raise RuntimeError(f'The trusted standalone run or archive changed in {folder}')
            mode_data[mode] = west.read_json(folder / 'audio.json')['windows']
        differences = {}
        for phase in PHASES:
            measured = (mode_data['candidate'][phase]['p95_peak_dbfs']
                        - mode_data['baseline'][phase]['p95_peak_dbfs'])
            native_gain = expected[scene][phase]['db']
            if abs(measured - native_gain) > 1.:
                raise RuntimeError(f'Windows peak change differs from Unreal gain by over 1 dB at {scene} {phase}')
            differences[phase] = dict(native_gain_db=native_gain, observed_difference_db=measured)
        results[scene] = dict(session_peak_windows=mode_data, difference=differences)
    west.write_json(OUTPUT / 'standalone-comparison.json',
                    dict(scenes=results, archives=identities, metric='Windows render-session p95 peaks'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'install', 'verify', 'listen', 'summarize', 'compare'))
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--mode', choices=tuple(ARCHIVES))
    parser.add_argument('--scene', choices=SCENES, default='day')
    parser.add_argument('--ignore-unfocused-game-gain', action='store_true',
                        help='Use a per-launch Unreal audio QA flag, preserving Windows audio settings.')
    parser.add_argument('--delay', type=float, default=0.)
    args = parser.parse_args()
    if args.action == 'clone':
        clone()
    elif args.action in ('install', 'verify'):
        maps(args.port, args.action == 'install')
    elif args.action == 'listen' and args.mode and 0 <= args.delay <= 30:
        launch(args.mode, args.scene, args.ignore_unfocused_game_gain, args.delay)
    elif args.action == 'summarize' and args.mode:
        summarize(session_folder(args.mode, args.scene, args.ignore_unfocused_game_gain))
    elif args.action == 'compare':
        compare_qa_sessions()
    else:
        parser.error('Provide a package mode for launching or analyzing the standalone session')
