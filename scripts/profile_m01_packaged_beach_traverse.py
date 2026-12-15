"""Measure timed DXGI presents during the certified M01 packaged beach walk."""

import argparse
import collections
import csv
import ctypes
from ctypes import wintypes
import json
import re
import subprocess
import sys
import time
import uuid

from check_m01_packaged_beach_traverse import AUDIT, DURATION_S, GAME, LEVEL, ROOT, digest, read_frames, summarize


PROFILER = ROOT / '.local/tools/PresentMon-2.5.1-x64.exe'
VERIFIED_RUN = ROOT / 'reports/local/m01-packaged-beach-traverse-radeon'
WARMUP_S = 30
CAPTURE_S = 120
DISPLAY_CVARS = 'r.ScreenPercentage,r.SecondaryScreenPercentage.GameViewport,r.DynamicRes.OperationMode,sg.ResolutionQuality'


def window_dimensions(pid):
    """Enumerate by owned HWND so an SW_HIDE launch can still yield client dimensions."""
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    rect = user32.GetClientRect
    rect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    title = user32.GetWindowTextW
    title.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    visible = user32.IsWindowVisible
    visible.argtypes = (wintypes.HWND,)
    window_dpi = user32.GetDpiForWindow
    window_dpi.argtypes = (wintypes.HWND,)
    window_dpi.restype = wintypes.UINT
    owner = user32.GetWindowThreadProcessId
    owner.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    dpi = user32.SetThreadDpiAwarenessContext
    dpi.argtypes = (wintypes.HANDLE,)
    dpi.restype = wintypes.HANDLE
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    windows = []

    @callback
    def capture(hwnd, _):
        window_pid = wintypes.DWORD()
        owner(hwnd, ctypes.byref(window_pid))
        bounds = wintypes.RECT()
        name = ctypes.create_unicode_buffer(256)
        if window_pid.value == pid and rect(hwnd, ctypes.byref(bounds)) and title(hwnd, name, len(name)):
            width, height = bounds.right - bounds.left, bounds.bottom - bounds.top
            if width > 0 and height > 0:
                windows.append({'title': name.value, 'width': width, 'height': height,
                                'dpi': window_dpi(hwnd) or None, 'visible': bool(visible(hwnd))})
        return True

    previous_dpi = dpi(wintypes.HANDLE(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    try:
        user32.EnumWindows.argtypes = (callback, wintypes.LPARAM)
        user32.EnumWindows(capture, 0)
    finally:
        if previous_dpi:
            dpi(previous_dpi)
    return {'per_monitor_v2': bool(previous_dpi), 'windows': windows}


def run_capture(output, route, game_path=GAME, extra_arguments=()):
    log = output / 'traverse.log'
    frames = output / 'frames.csv'
    raw_present = output / 'presentmon.csv'
    arguments = [str(game_path), LEVEL, '-windowed', '-ForceRes', '-ResX=1920', '-ResY=1080', '-dx12',
                 '-unattended', '-NoSplash', '-NoSound', '-NoTraceServer', '-UDPMESSAGING_TRANSPORT_ENABLE=0',
                 f'-ABSLOG={log}', f'-SanctuaryBeachTraverse={route}', f'-SanctuaryBeachTraverseReport={frames}',
                 f'-ExecCmds=r.RenderTargetPool.LogCreationSizes 1,{DISPLAY_CVARS}', *extra_arguments]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with subprocess.Popen(arguments, cwd=game_path.parent, startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW) as game:
        try:
            started = time.monotonic()
            print(f'Warming the packaged route for {WARMUP_S} seconds (PID {game.pid})', flush=True)
            time.sleep(WARMUP_S)
            if game.poll() is not None:
                raise RuntimeError(f'Native route exited during warm-up. Inspect {log}.')
            before = window_dimensions(game.pid)
            print(f'Capturing {CAPTURE_S} seconds of moving presents', flush=True)
            capture_started = time.monotonic()
            with (output / 'presentmon.log').open('x') as capture_log:
                capture = subprocess.run([
                    str(PROFILER), '--process_id', str(game.pid), '--output_file', str(raw_present),
                    '--timed', str(CAPTURE_S), '--terminate_after_timed', '--terminate_on_proc_exit',
                    '--session_name', f'SanctuaryWalk-{uuid.uuid4().hex}', '--no_console_stats', '--no_track_input',
                ], stdout=capture_log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=CAPTURE_S + 25, check=False)
            capture_ended = time.monotonic()
            after = window_dimensions(game.pid)
            exit_code = game.wait(timeout=130)
            capture_info = {
                'game_pid': game.pid, 'native_exit_code': exit_code, 'presentmon_exit_code': capture.returncode,
                'capture_process_seconds_from_launch': [capture_started - started, capture_ended - started],
                'game_exit_seconds_from_launch': time.monotonic() - started,
                'client_before_capture': before, 'client_after_capture': after,
            }
        finally:
            if game.poll() is None:
                game.kill()
                game.wait(timeout=15)
    (output / 'capture.json').write_text(json.dumps(capture_info, indent=2) + '\n', encoding='utf-8')
    return capture_info, log, raw_present, frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, help='Unique suffix for the local run directory')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple unique run suffix')
    verified = json.loads((VERIFIED_RUN / 'summary.json').read_text(encoding='utf-8'))
    audit = json.loads(AUDIT.read_text(encoding='utf-8'))
    if (not verified['passed'] or digest(GAME) != verified['executable_sha256']
            or digest(AUDIT) != verified['audit_sha256'] or digest(ROOT / audit['map']['path']) != verified['map_sha256']):
        raise RuntimeError('The verified package, route audit and disposable map must match')
    route = VERIFIED_RUN / 'route.csv'
    with route.open(newline='', encoding='ascii') as stream:
        rows = list(csv.reader(stream))
    start_parameters = [audit['start_ground_elevation_m'], audit['centerline_clearance_m'] - audit['capsule_radius_m'],
                        audit['approximate_water_z_m'] + audit['maximum_wave_envelope_m']]
    if (rows[0] != ['SANCTUARY_TRAVERSE_V1'] or [float(s) for s in rows[1]] != start_parameters
            or [[float(s) for s in row] for row in rows[2:]] != audit['waypoints_east_north_m']):
        raise RuntimeError('Native route file differs from its certified corridor')
    output = ROOT / f'reports/local/m01-packaged-beach-profile-{args.run}'
    output.mkdir()
    capture, log, presents, frames = run_capture(output, route)
    game_log = log.read_text(encoding='utf-8', errors='replace')
    native_pass = capture['native_exit_code'] == 0 and 'LogSanctuaryBeachTraverse: Display: PASS:' in game_log
    route_summary = summarize({'frames': read_frames(frames), 'ended': native_pass, 'interruption': None}, audit, DURATION_S)
    route_summary['limitations'] = ('Hidden standalone Development game with native synthetic movement, muted audio, '
                                    'one initial placement and sampled ground contact.')
    (output / 'walk.json').write_text(json.dumps(route_summary, indent=2) + '\n', encoding='utf-8')
    if capture['presentmon_exit_code'] or not presents.is_file() or not route_summary['passed']:
        raise RuntimeError(f'PresentMon or the native route failed. Inspect {output}.')
    with presents.open(newline='', encoding='utf-8-sig') as stream:
        records = list(csv.DictReader(stream))
    if not records or {int(row['ProcessID']) for row in records} != {capture['game_pid']}:
        raise RuntimeError('No PresentMon records for the exact owned process')
    swapchains = collections.Counter(row['SwapChainAddress'] for row in records)
    if len(swapchains) != 1:
        raise RuntimeError(f'Expected one game swap chain, found {dict(swapchains)}')
    observed_span = (float(records[-1]['TimeInMs']) - float(records[0]['TimeInMs'])) / 1000.
    if observed_span < CAPTURE_S - 1:
        raise RuntimeError(f'Incomplete timed capture, only {observed_span:.3f} seconds observed')
    subprocess.run([sys.executable, str(ROOT / 'scripts/summarize_presentmon.py'), str(presents),
                    '--activity', 'automated-walk'], check=True)
    capture.update(present_event_span_s=observed_span, swapchains=dict(swapchains),
                   executable_sha256=verified['executable_sha256'], route_sha256=digest(route),
                   layout_limit='Client dimensions are Win32 observations. Inspect traverse.log for sampled render-target allocations.',
                   limits='Muted, synthetic Development walk following one route. PresentMon app present and GPU timing '
                          'do not establish displayed FPS or broader gameplay performance.')
    (output / 'capture.json').write_text(json.dumps(capture, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
