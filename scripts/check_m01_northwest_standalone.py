"""Smoke both Northwest Shore maps with fresh user data and process-local HTTP disabled."""

import argparse
import csv
import ipaddress
from pathlib import Path
import re
import subprocess
import time

import check_m01_packaged_northwest_shoreline as package


ROOT = package.ROOT
REPORT = ROOT / 'reports/local/m01-northwest-standalone'
COOKED = Path('Saved/Cooked/Windows/Sanctuary/Content')
CONTROL_ASSETS = {
    'FirstPerson/Blueprints': ('BP_FirstPersonCharacter', 'BP_FirstPersonGameMode',
                              'BP_FirstPersonPlayerController', 'BP_FirstPersonCameraManager'),
    'GeneratedLocal/UI': ('WBP_Information', 'BP_SanctuaryLocationHUD'),
}
HTTP_OVERRIDES = '-ini:Engine:[HTTP]:bEnableHttp=false,[HTTP]:bUseNullHttp=true'
SITES = ('retained-ground', 'restored-ground')


def retained_control_assets():
    assets = {}
    for folder, names in CONTROL_ASSETS.items():
        for name in names:
            relative = COOKED / folder / name
            parts = [relative.with_suffix(suffix) for suffix in ('.uasset', '.uexp')]
            for part in parts:
                before, after = (package.digest(project / part) for project in (package.SOURCE, package.TARGET))
                if before != after:
                    raise RuntimeError(f'Retained cooked control asset changed: {part}')
                assets[str(part.relative_to(COOKED))] = after
    return assets


def sample_owned_sockets(pid):
    result = subprocess.run(['netstat.exe', '-ano'], check=True, text=True, capture_output=True,
                            errors='replace', creationflags=subprocess.CREATE_NO_WINDOW, timeout=7)
    rows = (line.split() for line in result.stdout.splitlines())
    return {tuple(row[:-1]) for row in rows
            if len(row) >= 4 and row[0] in ('TCP', 'UDP') and row[-1] == str(pid)}


def nonlocal_tcp(row):
    if row[0] != 'TCP':
        return False
    address = ipaddress.ip_address(row[2].rsplit(':', 1)[0].strip('[]').split('%')[0])
    return not (address.is_loopback or address.is_unspecified
                or getattr(address, 'ipv4_mapped', None) and address.ipv4_mapped.is_loopback)


def socket_observations(rows):
    wildcard_listeners = [row for row in rows if row[0] == 'TCP' and row[-1] == 'LISTENING'
                          and row[1].rsplit(':', 1)[0] in ('0.0.0.0', '[::]')]
    return {'external_tcp_seen': any(map(nonlocal_tcp, rows)), 'wildcard_tcp_listeners': wildcard_listeners,
            'socket_free_in_samples': not rows}


def run_scene(output, scene, probes):
    output.mkdir()
    plan = output / 'views.csv'
    with plan.open('x', encoding='ascii', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['SANCTUARY_VISUAL_V1'])
        for name in SITES:
            view = probes[name]
            # Existing view receipts log Unreal yaw under the historical azimuth field.
            writer.writerow([name, view['E'], view['N'], view['feet'], view['azimuth'], view['pitch']])

    native = package.native
    exe = package.PACKAGES['candidate'] / native.BINARY
    map_name = native.route.LEVELS[scene]
    log = output / 'game.log'
    flags = [*native.RENDER, '-unattended', '-NoSplash', '-NoSound', '-NoTraceServer',
             '-UDPMESSAGING_TRANSPORT_ENABLE=0', HTTP_OVERRIDES, f'-UserDir={(output / "user").as_posix()}/',
             f'-ABSLOG={log}', f'-SanctuaryBeachVisualAudit={plan}', f'-SanctuaryBeachVisualOutput={output}']
    if scene == 'morning':
        flags.append('-SanctuarySandVisualMorning')
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    observed = set()
    samples = 0
    start = time.monotonic()
    with subprocess.Popen([str(exe), map_name, *flags], cwd=exe.parent, startupinfo=startup,
                          creationflags=subprocess.CREATE_NO_WINDOW) as game:
        try:
            while game.poll() is None:
                if time.monotonic() - start >= 50:
                    raise TimeoutError(f'Packaged {scene} did not complete the native audit')
                observed.update(sample_owned_sockets(game.pid))
                samples += 1
                time.sleep(.25)
        finally:
            if game.poll() is None:
                game.kill()
    duration = time.monotonic() - start
    info = log.read_text(encoding='utf-8', errors='replace')
    adapter = re.search(r'LogRHI:\s+Name: ([^\r\n]+)', info)
    loaded = re.findall(r'LogLoad: LoadMap: ([^?\s]+)', info)
    views = re.findall(r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)', info)
    if (game.returncode != 0 or not adapter or 'Radeon' not in adapter[1] or loaded != [map_name]
            or views != list(SITES) or HTTP_OVERRIDES not in info
            or 'LogSanctuaryBeachVisualAudit: Display: PASS:' not in info
            or 'Created online subsystem instance for: NULL' not in info or samples < 4):
        raise RuntimeError(f'Unexpected native startup, test, or socket sampling result for {scene}. See {log}')
    screenshots = {}
    for name in views:
        image = output / f'{name}.png'
        if native.visual.check_png(image) != [1920, 1080]:
            raise RuntimeError(f'Expected native 1080p for {image}')
        screenshots[name] = package.digest(image)
    rows = sorted(observed)
    evidence = {'map': map_name, 'pid': game.pid, 'exit_code': game.returncode, 'adapter': adapter[1].strip(),
                'duration_s': duration, 'owned_socket_snapshots': samples, 'socket_rows': rows,
                **socket_observations(rows), 'native_1080p_views_sha256': screenshots}
    package.west.write_json(output / 'scene.json', evidence)
    if evidence['external_tcp_seen']:
        raise RuntimeError(f'Observed non-loopback TCP endpoint for {scene}. See {output / "scene.json"}')
    print(f'{scene}: {samples} socket snapshots, {len(observed)} owned rows, native 1080p views and exit passed', flush=True)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='radeon', help='Unused name for this set of local reports')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use an unused simple report label')
    package.identity()
    assets = retained_control_assets()
    probes = package.west.read_json(package.OUTPUT / 'footing-radeon/complete.json')
    output = REPORT / args.run
    output.mkdir(parents=True)
    results = {scene: run_scene(output / scene, scene, probes[scene]) for scene in ('day', 'morning')}
    package.identity()
    package.west.write_json(output / 'verified.json', {'startup_passed': True, 'retained_control_assets': assets,
        'startup': results, 'process_http_overrides': HTTP_OVERRIDES,
        'socket_free_in_samples': all(scene['socket_free_in_samples'] for scene in results.values()),
        'limitations': 'Hidden, muted synthetic native smoke. Socket snapshots do not capture every packet or '
                       'prove operation with the network adapter disconnected. Physical input and listening were not tested.'})


if __name__ == '__main__':
    main()
