"""Compare the isolated FineSand and Daylight50 packages using one native QA binary."""

import argparse
import collections
import csv
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np

import capture_m01_packaged_beach_views as visual
import check_m01_daylight_packaged as native
import check_m01_daylight_route as route
import check_m01_dry_wedge_lighting as pixels
import check_m01_packaged_beach_traverse as walk
import profile_m01_packaged_beach_traverse as profile
from check_m01_pale_carbonate_sand import REGIONS, VIEWS
from stage_m01_daylight_50 import BASE_EXE, read_json, write_json
from stage_m01_pale_carbonate_sand import MATERIALS, COPY, EXPECTED_MAPS, OUTPUT, ROOT, SOURCE, expect_preserved, material_hashes


RENDER = native.RENDER
BASELINE = ROOT / '.local/package-FallRecoveryTrialV2Daylight50/Windows'
WITH_QA = ROOT / '.local/package-FallRecoveryTrialV2Daylight50SandQAControl/Windows'
CANDIDATE = ROOT / '.local/package-FallRecoveryTrialV2Daylight50FineSand/Windows'
BINARY = Path('Sanctuary/Binaries/Win64/Sanctuary.exe')
CONTENT = Path('Sanctuary/Content/Paks')
CREDITS = ROOT / 'docs/PROTOTYPE-CREDITS.md'
VIEWS_BY_SCENE = {'day': tuple(VIEWS), 'morning': ('north-grain', 'inland-dune', 'central-wash')}
FRAME_FIELDS = ('elapsed_s', 'world_s', 'yaw', 'pitch', 'feet_m')
WALK_LIMITS = ('Hidden standalone Win64 Development with synthetic movement and muted audio. '
               'Ground contact is sampled. PresentMon timings do not establish displayed FPS.')


def pak_hashes(directory):
    found = sorted((directory / CONTENT).glob('*'))
    if not found or not any(path.suffix == '.pak' for path in found):
        raise RuntimeError(f'Cooked package data is missing in {directory}')
    return {file.name: visual.digest(file) for file in found if file.is_file()}


def cooked_comparison():
    cooked = Path('Saved/Cooked/Windows/Sanctuary/Content/GeneratedLocal')
    result = {}
    groups = [('Maps', ('L_BeachPreview', 'L_BeachMorning'), True), ('Materials', MATERIALS, False)]
    for folder, names, unchanged in groups:
        for name in names:
            source, candidate = [root / cooked / folder for root in (SOURCE, COPY)]
            files = sorted(path.name for path in source.glob(name + '.*') if path.is_file())
            if not files or files != sorted(path.name for path in candidate.glob(name + '.*') if path.is_file()):
                raise RuntimeError(f'Unexpected cooked files for {name}')
            pairs = {file: [visual.digest(directory / file) for directory in (source, candidate)] for file in files}
            all_equal = all(before == after for before, after in pairs.values())
            if all_equal != unchanged:
                raise RuntimeError(f'Unexpected cooked content difference for {name}')
            result[name] = {'all_equal': all_equal, 'files': pairs}
    return result


def prepare():
    expect_preserved()
    saved = read_json(OUTPUT / 'reopen.json')
    if saved['maps'] != EXPECTED_MAPS or material_hashes(COPY) != saved['materials']:
        raise RuntimeError('The isolated shader candidate has changed since reopen verification')
    if visual.digest(BASELINE / BINARY) != BASE_EXE:
        raise RuntimeError('Expected the retained native visual QA baseline package')
    baseline_data = pak_hashes(BASELINE)
    candidate_exe = visual.digest(CANDIDATE / BINARY)
    if candidate_exe == BASE_EXE or candidate_exe != visual.digest(COPY / 'Binaries/Win64/Sanctuary.exe'):
        raise RuntimeError('Expected the newly built isolated native QA executable')
    if pak_hashes(CANDIDATE) == baseline_data:
        raise RuntimeError('FineSand archive must contain a new cook')
    cooked = cooked_comparison()
    if WITH_QA.parent.exists() or (OUTPUT / 'package-identity.json').exists():
        raise FileExistsError('Control archive and its manifest require fresh paths')
    if WITH_QA.parent.parent.resolve() != (ROOT / '.local').resolve():
        raise RuntimeError('Control archive is outside the workspace')
    shutil.copytree(BASELINE, WITH_QA)
    shutil.copy2(CANDIDATE / BINARY, WITH_QA / BINARY)
    candidate_symbols = CANDIDATE / BINARY.with_suffix('.pdb')
    if candidate_symbols.is_file():
        shutil.copy2(candidate_symbols, WITH_QA / BINARY.with_suffix('.pdb'))
    if pak_hashes(WITH_QA) != baseline_data or visual.digest(BASELINE / BINARY) != BASE_EXE:
        raise RuntimeError('Creating a QA control altered baseline game data')
    write_json(OUTPUT / 'package-identity.json', {'candidate': str(CANDIDATE), 'baseline_qa_copy': str(WITH_QA),
        'common_qa_executable_sha256': candidate_exe, 'baseline_data': baseline_data,
        'candidate_data': pak_hashes(CANDIDATE), 'saved_maps': EXPECTED_MAPS, 'materials': saved['materials']})
    write_json(OUTPUT / 'cooked-map-and-material-check.json', cooked)


def require_identity():
    manifest = read_json(OUTPUT / 'package-identity.json')
    for package, tag in ((WITH_QA, 'baseline'), (CANDIDATE, 'candidate')):
        if (visual.digest(package / BINARY) != manifest['common_qa_executable_sha256']
                or visual.digest((package / BINARY).parent / 'CREDITS.md') != visual.digest(CREDITS)
                or pak_hashes(package) != manifest[f'{tag}_data']):
            raise RuntimeError(f'Package identity or credits changed in {package}')
    if visual.digest(BASELINE / BINARY) != BASE_EXE or pak_hashes(BASELINE) != manifest['baseline_data']:
        raise RuntimeError('The unmodified baseline package changed')


def play(package, scene, flags, log_path, timeout):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    game = package / BINARY
    user_dir = (log_path.parent / 'user').as_posix() + '/'
    process = subprocess.run([str(game), route.LEVELS[scene], *RENDER, '-unattended', '-NoSplash',
        '-NoSound', '-NoTraceServer', '-UDPMESSAGING_TRANSPORT_ENABLE=0',
        f'-UserDir={user_dir}', f'-ABSLOG={log_path}', *flags],
        cwd=game.parent, startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=timeout)
    log = log_path.read_text(encoding='utf-8', errors='replace')
    adapter = re.search(r'LogRHI:\s+Name: ([^\r\n]+)', log)
    if (process.returncode or 'LogD3D12RHI: Chosen D3D12 Adapter Id' not in log
            or not adapter or 'Radeon' not in adapter.group(1)):
        raise RuntimeError(f'Native Radeon run failed. Inspect {log_path}.')
    return log, adapter.group(1).strip()


def camera_plan(path, names, sources):
    data = []
    for name in names:
        source_name, pitch = VIEWS[name]
        source = sources[source_name]
        data.append([name, source['E'], source['N'], source['feet'],
                     (source['grid_heading_deg'] - 90.) % 360., source['pitch'] if pitch is None else pitch])
    with path.open('x', newline='', encoding='ascii') as stream:
        csv.writer(stream).writerows([['SANCTUARY_VISUAL_V1'], *data])


def capture_views(package, scene, directory, plan):
    directory.mkdir()
    flags = ['-ExecCmds=r.Water.OverrideWavesTime 20', f'-SanctuaryBeachVisualAudit={plan}',
             f'-SanctuaryBeachVisualOutput={directory}']
    if scene == 'morning':
        flags.append('-SanctuarySandVisualMorning')
    log, adapter = play(package, scene, flags, directory / 'capture.log', 100)
    if ('LogSanctuaryBeachVisualAudit: Display: PASS:' not in log
            or not re.search(r'r\.Water\.OverrideWavesTime\s*=\s*"?20\b', log)):
        raise RuntimeError(f'Unverified native fixed views in {directory}')
    fields = ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov', 'world')
    line = r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)' + ''.join(fr' {key}=(-?[\d.]+)' for key in fields)
    actual = {match[0]: dict(zip(fields, map(float, match[1:]))) for match in re.findall(line, log)}
    if tuple(actual) != VIEWS_BY_SCENE[scene]:
        raise RuntimeError(f'Native camera evidence is incomplete for {directory}')
    for name, view in actual.items():
        image = directory / f'{name}.png'
        if visual.check_png(image) != [1920, 1080]:
            raise RuntimeError(f'Expected native 1920 × 1080 PNG at {image}')
        view['sha256'] = visual.digest(image)
    return {'adapter': adapter, 'views': actual}


def region(image, bounds):
    height, width = image.shape[:2]
    left, top, right, bottom = (round(value * dim) for value, dim in zip(bounds, (width, height, width, height)))
    return pixels.luma(image[top:bottom, left:right])


def fixed_views(output):
    sources = route.known_views()
    result = {}
    for scene, names in VIEWS_BY_SCENE.items():
        plan = output / f'{scene}-views.csv'
        camera_plan(plan, names, sources)
        captures = {mode: capture_views(package, scene, output / f'{scene}-{mode}', plan)
                    for mode, package in (('baseline', WITH_QA), ('candidate', CANDIDATE))}
        measurements = {}
        for name in names:
            a, b = [captures[mode]['views'][name] for mode in ('baseline', 'candidate')]
            if max(abs(a[key]-b[key]) for key in ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov')) > .02:
                raise RuntimeError(f'Screenshot camera mismatch for {scene}/{name}')
            regions = REGIONS.get(f'{scene}-{name}', {})
            images = [pixels.read_image(output / f'{scene}-{mode}' / f'{name}.png')
                      for mode in ('baseline', 'candidate')]
            measurements[name] = {label: [float(region(image, limits).mean()) for image in images]
                                  for label, limits in regions.items()}
        result[scene] = {'captures': captures, 'mean_luma_255_baseline_and_candidate': measurements}
    write_json(output / 'matched-views.json', result)


def exposure_turn(package, output):
    output.mkdir()
    log, adapter = play(package, 'day', [f'-SanctuarySandTurnAudit={output}'], output / 'turn.log', 90)
    match = re.search(r'LogSanctuarySandTurn: Display: ADAPTATION ([1-9]\d*) WAVE_OVERRIDE (-[\d.]+)', log)
    if 'LogSanctuarySandTurn: Display: PASS:' not in log or not match:
        raise RuntimeError(f'Unverified auto exposure or time series in {output}')
    samples = []
    pattern = (r'LogSanctuarySandTurn: Display: FRAME (\d+) time=([\d.]+) world=([\d.]+)'
               r' yaw=([\d.]+) pitch=(-?[\d.]+) feet=([\d.]+)')
    for row in re.findall(pattern, log):
        index = int(row[0])
        image = output / f'frame-{index:03d}.png'
        if index != len(samples) or visual.check_png(image) != [1920, 1080]:
            raise RuntimeError(f'Turn frame order or image dimensions changed in {output}')
        samples.append({'index': index, 'image': image.name, **dict(zip(FRAME_FIELDS, map(float, row[1:])))})
    elapsed = np.asarray([row['elapsed_s'] for row in samples])
    gaps = np.diff(elapsed)
    if (len(samples) < 47 or not (gaps > 0.).all() or max(gaps) >= .5
            or elapsed[0] > .3 or elapsed[-1] < 12.5):
        raise RuntimeError(f'Turn sequence missed the planned coverage in {output}')
    samples_at_water = [row for row in samples if 2.95 <= row['elapsed_s'] < 7.]
    for row in samples_at_water:
        if abs(row['yaw'] - 267.) > .1 or abs(row['pitch'] + 12.) > .1:
            raise RuntimeError('Unexpected camera orientation during the sea-facing hold')
        image = pixels.read_image(output / row['image'])
        sea = region(image, (.70, .34, .92, .44))
        surf = region(image, (.68, .44, .98, .57))
        dry = region(image, (.25, .70, .65, .91))
        row.update(water_luma=float(sea.mean()), dry_sand_luma=float(dry.mean()),
                   shoreline_pixels_below_40=int((surf < 40.).sum()))
    write_json(output / 'frames.json', {'adapter': adapter, 'eye_adaptation_quality': int(match[1]),
        'wave_time_override': float(match[2]), 'max_sample_gap_s': float(max(gaps)), 'frames': samples,
        'early_water_mean_luma': samples_at_water[0]['water_luma'],
        'settled_water_mean_luma': float(np.median([row['water_luma'] for row in samples_at_water[-4:]])),
        'settled_dry_sand_mean_luma': float(np.median([row['dry_sand_luma'] for row in samples_at_water[-4:]])),
        'max_near_black_waterline_pixels': max(row['shoreline_pixels_below_40'] for row in samples_at_water)})
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-n', '-framerate', '4',
                    '-i', str(output / 'frame-%03d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    str(output / 'sampled-turn.mp4')], check=True)


def moving_walk(package, output):
    output.mkdir()
    verified = read_json(profile.VERIFIED_RUN / 'summary.json')
    audit = read_json(walk.AUDIT)
    if not verified['passed'] or visual.digest(walk.AUDIT) != verified['audit_sha256']:
        raise RuntimeError('The inherited certified walk plan has changed')
    plan = profile.VERIFIED_RUN / 'route.csv'
    user_dir = (output / 'user').as_posix() + '/'
    capture, log, presents, frames = profile.run_capture(output, plan, package / BINARY, (f'-UserDir={user_dir}',))
    summarize_walk(output, plan, audit, capture, log, presents, frames)


def renderer_dimensions(package, output):
    output.mkdir()
    frames = output / 'views'
    frames.mkdir()
    storage = output / 'dump'
    storage.mkdir()
    cameras = output / 'views.csv'
    camera_plan(cameras, ('north-beach', 'central-wash'), route.known_views())
    commands = ','.join(('r.DumpGPU.Texture 1', 'r.DumpGPU.Buffer 0', 'r.DumpGPU.PassParameters 0',
                        'r.DumpGPU.Profile 0', 'r.DumpGPU.Delay 5', 'r.DumpGPU.Upload 0', 'r.DumpGPU.Explore 0',
                        'r.DumpGPU.Root *TemporalSuperResolution*', f'r.DumpGPU.Directory {storage.as_posix()}',
                        'DumpGPU'))
    log, adapter = play(package, 'day', [f'-ExecCmds={commands}', f'-SanctuaryBeachVisualAudit={cameras}',
        f'-SanctuaryBeachVisualOutput={frames}'], output / 'descriptor.log', 90)
    if 'LogSanctuaryBeachVisualAudit: Display: PASS:' not in log:
        raise RuntimeError('The renderer dimension check did not reach the verified game camera')
    passes, = storage.glob('*/Base/Passes.json')
    found = sorted(set(re.findall(r'TemporalSuperResolution\([^)]*\) (\d+x\d+) -> (\d+x\d+)',
                                passes.read_text(encoding='utf-8', errors='replace'))))
    if len(found) != 1 or found[0][1] != '1920x1080':
        raise RuntimeError(f'Unexpected active TSR dimensions {found}')
    write_json(output / 'dimensions.json', {'adapter': adapter, 'tsr_active_input': found[0][0],
        'tsr_output': found[0][1], 'pass_log': str(passes.relative_to(output)),
        'limitation': 'One separate, stationary GPU descriptor at the same package rendering settings.'})


def summarize_walk(output, plan, audit, capture, log, presents, frames):
    text = log.read_text(encoding='utf-8', errors='replace')
    adapter = re.search(r'LogRHI:\s+Name: ([^\r\n]+)', text)
    native_pass = (capture['native_exit_code'] == 0
                   and 'LogSanctuaryBeachTraverse: Display: PASS:' in text
                   and adapter and 'Radeon' in adapter.group(1))
    summary = walk.summarize({'frames': walk.read_frames(frames), 'ended': native_pass, 'interruption': None},
                             audit, walk.DURATION_S)
    summary['limitations'] = WALK_LIMITS
    walk_report = output / 'walk.json'
    if walk_report.exists():
        existing = read_json(walk_report)
        existing['limitations'] = WALK_LIMITS
        if summary != existing:
            raise RuntimeError('The existing route summary no longer matches its recorded frames')
    else:
        write_json(walk_report, summary)
    if not summary['passed'] or capture['presentmon_exit_code'] or not presents.is_file():
        raise RuntimeError(f'Native walk or PresentMon collection failed in {output}')
    with presents.open(newline='', encoding='utf-8-sig') as stream:
        records = list(csv.DictReader(stream))
    if not records or {int(row['ProcessID']) for row in records} != {capture['game_pid']}:
        raise RuntimeError('The PresentMon output is not for the candidate process')
    swapchains = collections.Counter(row['SwapChainAddress'] for row in records)
    span = (float(records[-1]['TimeInMs']) - float(records[0]['TimeInMs'])) / 1000.
    # ETW attachment can consume part of the client-requested interval. Report
    # the measured event duration, with a separate short allowance for attachment.
    if len(swapchains) != 1 or span < 115.:
        raise RuntimeError(f'Incomplete timed interval or extra swapchain in {output}')
    capture.update(adapter=adapter.group(1).strip(), present_event_span_s=span, swapchains=dict(swapchains),
                   plan_sha256=visual.digest(plan))
    write_json(output / 'observed-present-events.json', capture)
    subprocess.run([sys.executable, str(ROOT / 'scripts/summarize_presentmon.py'), str(presents),
                    '--activity', 'automated-walk'], check=True)


def common_walk_window(output):
    streams = {}
    for mode in ('baseline', 'candidate'):
        with (output / mode / 'presentmon.csv').open(newline='', encoding='utf-8-sig') as stream:
            streams[mode] = list(csv.DictReader(stream))
    start = 1000. * math.ceil(max(float(rows[0]['TimeInMs']) for rows in streams.values()) / 1000.)
    end = 1000. * math.floor(min(float(rows[-1]['TimeInMs']) for rows in streams.values()) / 1000.)
    if end - start < 114000.:
        raise RuntimeError('Too little common PresentMon time to compare the two routes')
    summary = {}
    for mode, events in streams.items():
        selected = [event for event in events if start <= float(event['TimeInMs']) <= end]
        timings = {}
        for key in ('MsBetweenPresents', 'MsGPUTime'):
            values = np.asarray([float(event[key]) for event in selected])
            timings[key] = {'median_ms': float(np.median(values)), 'p95_ms': float(np.percentile(values, 95)),
                'p99_ms': float(np.percentile(values, 99)), 'max_ms': float(values.max()),
                'above_33_333_ms': int((values > 33.333).sum())}
        summary[mode] = {'common_requested_interval_ms': [start, end], 'records': len(selected),
            'modes': dict(collections.Counter(row['PresentMode'] for row in selected)), 'timings': timings}
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'views', 'turn', 'walk', 'dimensions'))
    parser.add_argument('--run', default='radeon')
    parser.add_argument('--mode', choices=('baseline', 'candidate'))
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare()
        return
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple run suffix')
    require_identity()
    output = OUTPUT / f'{args.action}-{args.run}'
    if args.mode and args.action == 'views':
        parser.error('Matched stills require both packages')
    output.mkdir(exist_ok=bool(args.mode))
    if args.action == 'views':
        fixed_views(output)
    else:
        function = {'turn': exposure_turn, 'walk': moving_walk, 'dimensions': renderer_dimensions}[args.action]
        for mode, package in (('baseline', WITH_QA), ('candidate', CANDIDATE)):
            if args.mode and mode != args.mode:
                continue
            print(args.action, mode, flush=True)
            function(package, output / mode)
        if args.action == 'walk' and all((output / mode / 'observed-present-events.json').is_file()
                                         for mode in ('baseline', 'candidate')):
            write_json(output / 'common-window.json', common_walk_window(output))


if __name__ == '__main__':
    main()
