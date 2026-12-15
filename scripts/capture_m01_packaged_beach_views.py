"""Capture and record native ground-level views from a separate M01 visual QA package."""

import argparse
import json
import re
import struct
import subprocess

from check_m01_packaged_beach_traverse import AUDIT, LEVEL, ROOT, digest, read_frames


VERIFIED = ROOT / 'reports/local/m01-packaged-beach-traverse-radeon'
PACKAGE = ROOT / '.local/package-FallRecoveryTrialV2-Visual/Windows/Sanctuary/Binaries/Win64'
VIEWS = (
    ('01-west-shore', 10., 80., -8.),
    ('02-north-beach', 200., 49., -12.),
    ('03-inland-dune', 360., 168., -5.),
    ('04-central-shallows', 503., 36., -12.),
    ('05-central-wash', 635., 357., -13.),
    ('06-south-bend-a', 721., 98., -12.),
    ('07-south-bend-b', 721., 98., -12.),
    ('08-islands-southeast', 805., 94., -3.),
    ('09-northwest-coast', 805., 316., -6.),
    ('10-mokulua-bearing', 10., 106., -1.5),
    ('11-offshore-strip', 635., 62., -2.),
)


def check_png(path):
    with path.open('rb') as image:
        sig, length, chunk, width, height = struct.unpack('>8sI4sII', image.read(24))
        if sig != b'\x89PNG\r\n\x1a\n' or chunk != b'IHDR' or length != 13:
            raise RuntimeError(f'Invalid native PNG {path}')
        return [width, height]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, help='Unique local evidence label')
    parser.add_argument('--view', action='append', choices=[view[0] for view in VIEWS],
                        help='Capture this named view only. Repeat to choose multiple views.')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use an unused simple run label')
    verified = json.loads((VERIFIED / 'summary.json').read_text(encoding='utf-8'))
    audit = json.loads(AUDIT.read_text(encoding='utf-8'))
    if (not verified['passed'] or digest(AUDIT) != verified['audit_sha256']
            or digest(ROOT / audit['map']['path']) != verified['map_sha256']):
        raise RuntimeError('Expected the verified walk and disposable map with matching audit hashes')
    if digest(PACKAGE / 'CREDITS.md') != digest(ROOT / 'docs/PROTOTYPE-CREDITS.md'):
        raise RuntimeError('Visual package credits differ from the reviewed prototype credits')
    frames = read_frames(VERIFIED / 'frames.csv')
    output = ROOT / f'reports/local/m01-packaged-beach-visual-{args.run}'
    output.mkdir()
    plan = output / 'views.csv'
    nearest = [(name, min(frames, key=lambda row: abs(row[8] - station)), yaw, pitch)
               for name, station, yaw, pitch in VIEWS if not args.view or name in args.view]
    with plan.open('x', encoding='ascii') as stream:
        stream.write('SANCTUARY_VISUAL_V1\n')
        for name, row, heading, pitch in nearest:
            if row[5:8] != [1., 0., 0.]:
                raise RuntimeError(f'{name} is missing grounded-route evidence')
            # Unreal yaw zero faces +X (east). Grid heading zero faces -Y (north).
            yaw = (heading - 90.) % 360.
            stream.write(f'{name},{row[2]:.6f},{row[3]:.6f},{row[4]:.6f},{yaw},{pitch}\n')

    log_path = output / 'capture.log'
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    game = PACKAGE / 'Sanctuary.exe'
    process = subprocess.run([
        str(game), LEVEL, '-windowed', '-ForceRes', '-ResX=1920', '-ResY=1080', '-dx12', '-unattended',
        '-NoSplash', '-NoSound', '-NoTraceServer', '-UDPMESSAGING_TRANSPORT_ENABLE=0', f'-ABSLOG={log_path}',
        f'-SanctuaryBeachVisualAudit={plan}', f'-SanctuaryBeachVisualOutput={output}',
    ], cwd=PACKAGE, startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=120, check=False)
    log = log_path.read_text(encoding='utf-8', errors='replace')
    adapter = re.search(r'LogRHI:\s+Name: ([^\r\n]+)', log)
    if (process.returncode != 0 or 'LogSanctuaryBeachVisualAudit: Display: PASS:' not in log
            or 'LogD3D12RHI: Chosen D3D12 Adapter Id' not in log or not adapter or 'Radeon' not in adapter.group(1)):
        raise RuntimeError(f'Native Radeon visual capture failed. Inspect {log_path}.')
    names = ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov', 'world')
    pattern = r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)' + ''.join(fr' {key}=(-?[\d.]+)' for key in names)
    actual_views = {match[0]: dict(zip(names, map(float, match[1:]))) for match in re.findall(pattern, log)}
    for name, row, heading, pitch in nearest:
        image = output / f'{name}.png'
        view = actual_views[name]
        view['grid_heading_deg'] = (view.pop('azimuth') + 90.) % 360.
        view.update(route_station_m=row[8], image=image.name, dimensions_px=check_png(image), sha256=digest(image))
        if view['dimensions_px'] != [1920, 1080] or abs(view['grid_heading_deg'] - heading) > .25 or abs(view['pitch'] - pitch) > .25:
            raise RuntimeError(f'{name} did not produce the required dimensions and camera heading')
    summary = {'adapter': adapter.group(1).strip(), 'map_sha256': verified['map_sha256'],
               'package_executable_sha256': digest(game), 'route_audit_sha256': digest(AUDIT),
               'provenance': 'Rendered Project Sanctuary imagery only. Source and license details in docs/PROTOTYPE-CREDITS.md.',
               'limitations': 'Static first-person screenshots sampled at grounded positions from one certified route and daytime preset. '
                              'The same-camera pair samples two instants and does not verify continuous waves or whole-coast behavior.',
               'views': actual_views}
    (output / 'capture.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
