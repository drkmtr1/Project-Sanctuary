"""Compare fixed Radeon screenshots of the separate daylight packages and walk the candidate."""

import argparse
import csv
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

import capture_m01_packaged_beach_views as visual
import check_m01_daylight_route as preflight
import check_m01_dry_wedge_lighting as wedge
import check_m01_packaged_beach_traverse as traverse
import stage_m01_daylight_50 as stage


ARCHIVE = visual.ROOT / '.local/package-FallRecoveryTrialV2Daylight50/Windows/Sanctuary/Binaries/Win64'
RENDER = ['-windowed', '-ForceRes', '-ResX=1920', '-ResY=1080', '-dx12']


def cooked_map_comparison():
    relative = Path('Saved/Cooked/Windows/Sanctuary') / preflight.MAP_DIR
    comparison = {}
    for name, map_path in preflight.MAPS.items():
        parts = [map_path.with_suffix(suffix).name for suffix in ('.umap', '.uexp', '.ubulk')]
        base, changed = [{part: visual.digest(project / relative / part) for part in parts}
                         for project in (preflight.SOURCE, stage.TARGET)]
        comparison[name] = {'byte_identical': base == changed, 'original': base, 'candidate': changed}
    if not comparison['morning']['byte_identical'] or comparison['day']['byte_identical']:
        raise RuntimeError('The separately cooked morning must match while the cooked daytime map changes')
    return comparison


def camera_plan(path):
    rows = []
    for run in preflight.VISUAL_RUNS:
        with (preflight.REPORTS / run / 'views.csv').open(newline='', encoding='ascii') as stream:
            plans = csv.reader(stream)
            if next(plans) != ['SANCTUARY_VISUAL_V1']:
                raise RuntimeError('Invalid prior native camera plan')
            rows.extend(plans)
    wedged = preflight.known_views()['12-dry-wedge']
    rows.append(['12-dry-wedge', wedged['E'], wedged['N'], wedged['feet'],
                 (wedged['grid_heading_deg'] - 90.) % 360., wedged['pitch']])
    if len(rows) != 12 or len({row[0] for row in rows}) != 12:
        raise RuntimeError('Expected all 12 distinct named cameras')
    with path.open('x', newline='', encoding='ascii') as stream:
        csv.writer(stream).writerows([['SANCTUARY_VISUAL_V1'], *rows])
    return rows


def play(package, flags, log_path, timeout):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    process = subprocess.run([
        str(package / 'Sanctuary.exe'), traverse.LEVEL, *RENDER, '-unattended', '-NoSplash', '-NoSound',
        '-NoTraceServer', '-UDPMESSAGING_TRANSPORT_ENABLE=0', f'-ABSLOG={log_path}', *flags,
    ], cwd=package, startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=timeout, check=False)
    log = log_path.read_text(encoding='utf-8', errors='replace')
    adapter = re.search(r'LogRHI:\s+Name: ([^\r\n]+)', log)
    if (process.returncode != 0 or 'LogD3D12RHI: Chosen D3D12 Adapter Id' not in log
            or not adapter or 'Radeon' not in adapter.group(1)):
        raise RuntimeError(f'Native Radeon process failed. Inspect {log_path}.')
    return log, adapter.group(1).strip()


def capture(package, directory, plan, rows):
    directory.mkdir()
    log, adapter = play(package, ['-ExecCmds=r.Water.OverrideWavesTime 20',
                                  f'-SanctuaryBeachVisualAudit={plan}',
                                  f'-SanctuaryBeachVisualOutput={directory}'], directory / 'capture.log', 150)
    if ('LogSanctuaryBeachVisualAudit: Display: PASS:' not in log
            or not re.search(r'r\.Water\.OverrideWavesTime\s*=\s*"?20\b', log)):
        raise RuntimeError(f'Visual audit or wave-freeze verification failed in {directory}')
    fields = ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov', 'world')
    line = r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)' + ''.join(fr' {key}=(-?[\d.]+)' for key in fields)
    actual = {match[0]: dict(zip(fields, map(float, match[1:]))) for match in re.findall(line, log)}
    if list(actual) != [row[0] for row in rows]:
        raise RuntimeError(f'Native camera evidence is incomplete for {directory}')
    for name, view in actual.items():
        image = directory / f'{name}.png'
        if visual.check_png(image) != [1920, 1080]:
            raise RuntimeError(f'Wrong native image dimensions for {image}')
        view['sha256'] = visual.digest(image)
    return {'adapter': adapter, 'views': actual}


def compare_photos(output, base, candidate):
    summary = {}
    for name, baseline in base['views'].items():
        tested = candidate['views'][name]
        deltas = [abs(tested[key] - baseline[key]) for key in ('E', 'N', 'feet', 'eye', 'pitch', 'azimuth', 'fov')]
        if max(deltas) > .02:
            raise RuntimeError(f'Matched packaged {name} camera moved by more than 0.02 m/degrees')
        a, b = [wedge.luma(wedge.read_image(output / phase / f'{name}.png')) for phase in ('day45', 'day50')]
        delta = b-a
        summary[name] = {'mean_luma_change': float(delta.mean()), 'p95_absolute_luma_change': float(np.percentile(abs(delta), 95)),
                         'max_pose_difference_m_or_deg': max(deltas)}
    return summary


def walk(output):
    verified = stage.read_json(visual.VERIFIED / 'summary.json')
    audit = stage.read_json(traverse.AUDIT)
    if not verified['passed'] or visual.digest(traverse.AUDIT) != verified['audit_sha256']:
        raise RuntimeError('Prior source-supported route audit did not pass')
    plan = output / 'walk-route.csv'
    shutil.copyfile(visual.VERIFIED / 'route.csv', plan)
    frames_file = output / 'walk-frames.csv'
    log, adapter = play(ARCHIVE, [f'-SanctuaryBeachTraverse={plan}', f'-SanctuaryBeachTraverseReport={frames_file}'],
                        output / 'walk.log', 420)
    verdict = re.search(r'LogSanctuaryBeachTraverse: (?:Display: )?(PASS: [^\r\n]+)', log)
    if not verdict:
        raise RuntimeError('Native daylight walking check did not pass')
    result = traverse.summarize({'frames': traverse.read_frames(frames_file), 'ended': True, 'interruption': None},
                                audit, traverse.DURATION_S)
    result.update(adapter=adapter, native_result=verdict.group(1),
                  limitations='Native synthetic movement in hidden Win64 Development D3D12. Audio disabled and no physical controls.')
    stage.write_json(output / 'walk.json', result)
    if not result['passed']:
        raise RuntimeError(f'Independent dry-walk checks failed. Inspect {output / "walk.json"}.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight', type=Path, required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--walk-only', action='store_true')
    args = parser.parse_args()
    report = args.preflight.resolve(strict=True)
    if report.parent != preflight.REPORTS or not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a workspace-local preflight and unique simple run label')
    reopened = stage.read_json(report / 'reopen.json')
    if not reopened['passed'] or stage.hashes(stage.TARGET) != reopened['saved_maps']:
        raise RuntimeError('Expected the verified saved daylight copy')
    stage.expect_clone(report)
    for package in (visual.PACKAGE, ARCHIVE):
        if (visual.digest(package / 'Sanctuary.exe') != stage.BASE_EXE
                or visual.digest(package / 'CREDITS.md') != visual.digest(visual.ROOT / 'docs/PROTOTYPE-CREDITS.md')):
            raise RuntimeError(f'Unexpected native visual binary or provenance for {package}')
    output = preflight.REPORTS / f'm01-daylight-packaged-{args.run}'
    output.mkdir()
    stage.write_json(output / 'cook-comparison.json', cooked_map_comparison())
    if not args.walk_only:
        plan = output / 'views.csv'
        rows = camera_plan(plan)
        base = capture(visual.PACKAGE, output / 'day45', plan, rows)
        print('Original packaged daylight views captured', flush=True)
        candidate = capture(ARCHIVE, output / 'day50', plan, rows)
        print('Candidate packaged daylight views captured', flush=True)
        stats = compare_photos(output, base, candidate)
        stage.write_json(output / 'visual.json', {'day45': base, 'day50': candidate, 'pairs': stats,
                                                  'day50_map_sha256': reopened['saved_maps']['day'],
                                                  'dimensions_px': [1920, 1080], 'frozen_waves_time_s': 20})
    print('Starting the candidate three-minute native walk', flush=True)
    walk(output)
    print(output, flush=True)


if __name__ == '__main__':
    main()
