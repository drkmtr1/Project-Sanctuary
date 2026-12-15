"""Run the native M01 dry beach traverse in the isolated Win64 Development package."""

import argparse
import csv
import json
import re
import subprocess
import time

from check_m01_beach_traverse import AUDIT, LEVEL, PROJECT, ROOT, digest, summarize


GAME = ROOT / '.local/package-FallRecoveryTrialV2-Traverse/Windows/Sanctuary/Binaries/Win64/Sanctuary.exe'
DURATION_S = 181.0
FRAME_COLUMNS = (
    'wall_s', 'world_s', 'east_m', 'north_m', 'capsule_bottom_z_m', 'grounded',
    'recoveries', 'unavailable', 'route_station_m', 'route_offset_m',
)


def run_game(arguments, log, timeout):
    if log.exists():
        raise FileExistsError(log)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    command = [str(GAME), LEVEL, '-unattended', '-NoSplash', '-NoSound', '-NoTraceServer',
               '-UDPMESSAGING_TRANSPORT_ENABLE=0', f'-ABSLOG={log}', *arguments]
    with subprocess.Popen(command, cwd=GAME.parent, startupinfo=startup,
                          creationflags=subprocess.CREATE_NO_WINDOW) as process:
        started = time.monotonic()
        while time.monotonic() - started < timeout:
            try:
                return process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                print(f'Native process still running at {time.monotonic() - started:.0f} s', flush=True)
        process.kill()
        process.wait(timeout=15)
        return None


def read_frames(path):
    with path.open(newline='', encoding='utf-8') as stream:
        rows = csv.reader(stream)
        if tuple(next(rows, [])) != FRAME_COLUMNS:
            raise RuntimeError('Unexpected native frame columns')
        return [[float(value) for value in row] for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, help='Unique suffix for the local run directory')
    parser.add_argument('--null-rhi', action='store_true', help='Debug movement without rendering')
    parser.add_argument('--fall-control', action='store_true', help='Run the existing NullRHI fall smoke first')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple unique run suffix')

    report = json.loads(AUDIT.read_text(encoding='utf-8'))
    for item in (report['map'], report['actor_inventory'], report['pawn_ocean_profile']):
        if digest(ROOT / item['path']) != item['sha256']:
            raise RuntimeError(f"Audited input changed: {item['path']}")
    if report['status'] != 'passed numerical route audit':
        raise RuntimeError('A passed numerical route audit is required')
    binary_hash = digest(GAME)
    if binary_hash != digest(PROJECT.parent / 'Binaries/Win64/Sanctuary.exe'):
        raise RuntimeError('Archived executable differs from the disposable Development build')

    output = ROOT / f'reports/local/m01-packaged-beach-traverse-{args.run}'
    output.mkdir()
    route = output / 'route.csv'
    native_log = output / 'traverse.log'
    frame_path = output / 'frames.csv'
    if args.fall_control:
        control_log = output / 'fall-control.log'
        control_exit = run_game(['-nullrhi', '-SanctuaryRecoverySmokeTest'], control_log, 75)
        control_text = control_log.read_text(encoding='utf-8', errors='replace') if control_log.exists() else ''
        if control_exit != 0 or not re.search(r'LogSanctuaryRecoverySmoke: (?:Display: )?PASS:', control_text):
            raise RuntimeError(f'Existing fall smoke did not pass: {control_log}')

    dry_minimum = report['approximate_water_z_m'] + report['maximum_wave_envelope_m']
    max_centre_offset = report['centerline_clearance_m'] - report['capsule_radius_m']
    route_rows = [['SANCTUARY_TRAVERSE_V1'],
                  [report['start_ground_elevation_m'], max_centre_offset, dry_minimum],
                  *report['waypoints_east_north_m']]
    with route.open('x', newline='', encoding='ascii') as stream:
        csv.writer(stream).writerows(route_rows)
    render_args = ['-nullrhi'] if args.null_rhi else ['-dx12', '-ResX=1920', '-ResY=1080', '-windowed']
    exit_code = run_game([*render_args, f'-SanctuaryBeachTraverse={route}',
                          f'-SanctuaryBeachTraverseReport={frame_path}'], native_log, 420)
    log = native_log.read_text(encoding='utf-8', errors='replace') if native_log.exists() else ''
    verdict = re.search(r'LogSanctuaryBeachTraverse: (?:Display: )?((?:PASS|FAIL): [^\r\n]+)', log)
    native_pass = exit_code == 0 and verdict is not None and verdict.group(1).startswith('PASS:')
    frames = read_frames(frame_path) if frame_path.is_file() else []
    adapter = re.search(r'LogRHI:\s+Name: ([^\r\n]+)', log)
    d3d12_chosen = 'LogD3D12RHI: Chosen D3D12 Adapter Id' in log
    interruption = None if native_pass else verdict.group(1) if verdict else f'Native test exit status {exit_code}'
    if len(frames) >= 10:
        summary = summarize({'frames': frames, 'ended': native_pass, 'interruption': interruption}, report, DURATION_S)
    else:
        summary = {'passed': False, 'interruption': interruption or 'Insufficient movement frames',
                   'frame_count': len(frames)}
    summary.update(
        passed=summary['passed'] and (args.null_rhi or (d3d12_chosen and adapter is not None)),
        native_exit_code=exit_code, native_result=verdict.group(1) if verdict else None,
        executable_sha256=binary_hash, audit_sha256=digest(AUDIT), map_sha256=report['map']['sha256'],
        adapter=adapter.group(1).strip() if adapter else None,
        d3d12_adapter_chosen=d3d12_chosen, render_flags=render_args, audio_enabled=False,
        existing_fall_smoke_passed=True if args.fall_control else None,
        frame_samples=str(frame_path.relative_to(ROOT)), native_log=str(native_log.relative_to(ROOT)),
        limitations='Hidden Development game window with native synthetic movement and one initial placement. '
                    'Audio was disabled. Sampled contact and interpolation do not establish physical control, '
                    'collision between ticks, visual quality, Shipping behavior, or gameplay performance.',
    )
    summary_path = output / 'summary.json'
    summary_path.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(summary_path)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
