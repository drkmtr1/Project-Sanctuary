"""Verify the packaged map-scoped FineSand exposure candidate against stock FineSand."""

import argparse
import csv
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np

import check_m01_daylight_route as route
import check_m01_dry_wedge_lighting as pixels
import check_m01_packaged_pale_carbonate_sand as native
from capture_m01_packaged_beach_views import check_png, digest
from check_m01_fine_sand_exposure import REGIONS
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_fine_sand_exposure import GAME, OUTPUT, PROJECT_NAME, ROOT, SOURCE, TARGET, expect_clone, verify_source


STOCK = ROOT / '.local/package-FallRecoveryTrialV2Daylight50FineSand/Windows'
CONTROL = ROOT / f'.local/package-{PROJECT_NAME}-StockQA/Windows'
CANDIDATE = ROOT / f'.local/package-{PROJECT_NAME}/Windows'
MODES = {'stock': CONTROL, 'exposure': CANDIDATE}
SCENES = ('day', 'morning')
BASE_VIEWS = ('01-west-shore', '02-north-beach', '03-inland-dune', '04-central-shallows', '05-central-wash',
              '06-south-bend-a', '08-islands-southeast', '09-northwest-coast', '10-mokulua-bearing')
REGION_NAMES = {'04-central-shallows': 'day-central-shallows', '05-central-wash': 'day-central-wash',
                '03-inland-dune': 'day-inland-dune'}


def compare_cooked():
    result = {}
    relative = Path('Saved/Cooked/Windows/Sanctuary/Content/GeneratedLocal')
    expected = {'Maps': ('L_BeachPreview', 'L_BeachMorning'), 'Materials': ('M_ParkLawn', 'M_Sand03_Approx')}
    for category, names in expected.items():
        stock, candidate = [project/relative/category for project in (SOURCE, TARGET)]
        for name in names:
            files = sorted(file.name for file in stock.glob(name+'.*') if file.is_file())
            if not files or files != sorted(file.name for file in candidate.glob(name+'.*') if file.is_file()):
                raise RuntimeError(f'Unexpected cooked files for {name}')
            pairs = {file: [digest(directory/file) for directory in (stock, candidate)] for file in files}
            same = all(before == after for before,after in pairs.values())
            if same != (category == 'Materials'):
                raise RuntimeError(f'Expected only cooked maps to differ, failed for {name}')
            result[name] = {'byte_identical': same, 'files': pairs}
    return result


def prepare():
    expect_clone()
    original = verify_source()
    reopened = read_json(OUTPUT/'reopen.json')
    relinked = read_json(OUTPUT/'qa-relink.json')
    if (hashes(TARGET) != reopened['maps'] or reopened['collision']['trace_count'] != 186
            or digest(TARGET/GAME) != relinked['binary_sha256']):
        raise RuntimeError('Expected the fresh verified maps and revised native QA binary')
    if digest(STOCK/native.BINARY) != relinked['stock_binary_sha256'] or native.pak_hashes(STOCK) != original['candidate_data']:
        raise RuntimeError('The baseline FineSand archive changed')
    if digest(CANDIDATE/native.BINARY) != relinked['binary_sha256'] or native.pak_hashes(CANDIDATE) == original['candidate_data']:
        raise RuntimeError('Expected the separate exposure cook and morning-capable QA binary')
    cooked = compare_cooked()
    if CONTROL.parent.exists() or (OUTPUT/'package-identity.json').exists():
        raise FileExistsError('The stock QA copy and manifest require fresh destinations')
    if CONTROL.parent.parent.resolve() != (ROOT/'.local').resolve():
        raise RuntimeError('The stock QA control must be inside the workspace')
    shutil.copytree(STOCK, CONTROL)
    shutil.copy2(CANDIDATE/native.BINARY, CONTROL/native.BINARY)
    symbols = native.BINARY.with_suffix('.pdb')
    if (CANDIDATE/symbols).is_file():
        shutil.copy2(CANDIDATE/symbols, CONTROL/symbols)
    if native.pak_hashes(CONTROL) != original['candidate_data']:
        raise RuntimeError('The stock QA copy no longer contains the original game data')
    write_json(OUTPUT/'package-identity.json', {'stock_executable_sha256': relinked['stock_binary_sha256'],
        'qa_executable_sha256': relinked['binary_sha256'], 'maps': reopened['maps'], 'cooked': cooked,
        'data': {'stock': native.pak_hashes(CONTROL), 'exposure': native.pak_hashes(CANDIDATE)}})


def require_identity():
    identity = read_json(OUTPUT/'package-identity.json')
    if digest(STOCK/native.BINARY) != identity['stock_executable_sha256'] or native.pak_hashes(STOCK) != identity['data']['stock']:
        raise RuntimeError('The retained FineSand archive changed')
    for mode, package in MODES.items():
        if (digest(package/native.BINARY) != identity['qa_executable_sha256']
                or native.pak_hashes(package) != identity['data'][mode]
                or digest((package/native.BINARY).parent/'CREDITS.md') != digest(native.CREDITS)):
            raise RuntimeError(f'Unexpected archive or credits for {mode}')


def regions(image, names):
    result = {}
    for key, bounds in names.items():
        sample = native.region(image, bounds)
        result[key] = {'mean_luma_255': float(sample.mean()), 'spatial_luma_std_255': float(sample.std())}
    result['whole_frame'] = {'peak_white_pct': float(100.*(image.min(axis=2) >= 250).mean())}
    return result


def view_plan(scene, file):
    sources = route.known_views()
    picks = {name: sources[name] for name in BASE_VIEWS}
    if scene == 'morning':
        # Morning sun is ~67.37 degrees clockwise from grid north in the saved map.
        # Aim toward it and include a glare/highlight control absent from the previous turns.
        picks['morning-sunward'] = {**sources['05-central-wash'], 'grid_heading_deg': 67.37, 'pitch': 4.}
    with file.open('x', newline='', encoding='ascii') as stream:
        csv.writer(stream).writerows([['SANCTUARY_VISUAL_V1'], *(
            (name, view['E'], view['N'], view['feet'], (view['grid_heading_deg']-90.)%360., view['pitch'])
            for name,view in picks.items())])
    return tuple(picks)


def stills(scene, package, folder, plan, names):
    folder.mkdir()
    flags = ['-ExecCmds=r.Water.OverrideWavesTime 20', f'-SanctuaryBeachVisualAudit={plan}',
             f'-SanctuaryBeachVisualOutput={folder}']
    if scene == 'morning':
        flags.append('-SanctuarySandVisualMorning')
    log, adapter = native.play(package, scene, flags, folder/'render.log', 115)
    if ('LogSanctuaryBeachVisualAudit: Display: PASS:' not in log
            or not re.search(r'r\.Water\.OverrideWavesTime\s*=\s*"?20\b', log)):
        raise RuntimeError(f'Fixed-view verification failed for {folder}')
    fields = ('E','N','feet','eye','azimuth','pitch','fov','world')
    pattern = r'LogSanctuaryBeachVisualAudit: Display: VIEW ([\w-]+)' + ''.join(fr' {field}=(-?[\d.]+)' for field in fields)
    frames = {row[0]: dict(zip(fields,map(float,row[1:]))) for row in re.findall(pattern,log)}
    if tuple(frames) != names:
        raise RuntimeError(f'Unmatched camera plans for {folder}')
    for name, row in frames.items():
        image = folder/(name+'.png')
        if check_png(image) != [1920,1080]:
            raise RuntimeError(f'Incorrect actual frame dimensions in {image}')
        array = pixels.read_image(image)
        visible = native.REGIONS.get(REGION_NAMES.get(name,''), {})
        values = regions(array, visible)
        row.update(image=image.name, sha256=digest(image), pixels=values)
    return {'adapter': adapter, 'views': frames}


def validate_views(output):
    evidence = {}
    for scene in SCENES:
        plan = output/f'{scene}.csv'
        names = view_plan(scene,plan)
        options = {mode: stills(scene,package,output/f'{scene}-{mode}',plan,names)
                   for mode, package in MODES.items()}
        first, second = [options[name]['views'] for name in MODES]
        for name in names:
            if max(abs(first[name][key]-second[name][key]) for key in ('E','N','feet','eye','fov','pitch','azimuth')) > .02:
                raise RuntimeError(f'Candidate camera does not match {scene}/{name}')
        evidence[scene] = options
        print('verified fixed views',scene,len(names),flush=True)
    write_json(output/'matched-views.json',evidence)


def turn(scene, package, folder):
    folder.mkdir()
    flags = [f'-SanctuarySandTurnAudit={folder}']
    if scene == 'morning':
        flags.append('-SanctuarySandTurnMorning')
    log, adapter = native.play(package, scene, flags, folder/'turn.log', 90)
    if ('LogSanctuarySandTurn: Display: PASS:' not in log
            or not re.search(r'LogSanctuarySandTurn: Display: ADAPTATION 2 WAVE_OVERRIDE -1\.0',log)):
        raise RuntimeError(f'Live-wave eye adaptation check failed in {folder}')
    pattern = (r'LogSanctuarySandTurn: Display: FRAME (\d+) time=([\d.]+) world=([\d.]+)'
               r' yaw=([\d.]+) pitch=(-?[\d.]+) feet=([\d.]+)')
    frames = []
    for row in re.findall(pattern,log):
        index = int(row[0])
        image = folder/f'frame-{index:03d}.png'
        if index != len(frames) or check_png(image) != [1920,1080]:
            raise RuntimeError(f'Turn frame order or resolution changed in {folder}')
        frames.append(dict(image=image.name, **dict(zip(native.FRAME_FIELDS,map(float,row[1:])))))
    elapsed = np.array([x['elapsed_s'] for x in frames])
    gaps = np.diff(elapsed)
    if len(frames) < 47 or min(gaps) <= 0. or max(gaps) >= .5 or elapsed[-1] < 12.5:
        raise RuntimeError(f'Turn cadence incomplete in {folder}')
    for frame in frames:
        array = pixels.read_image(folder/frame['image'])
        frame['near_white_pct'] = float(100.*(array.min(axis=2) >= 250).mean())
        if 3.0 <= frame['elapsed_s'] < 7.:
            if abs(frame['yaw']-267.) > .1 or abs(frame['pitch']+12.) > .1:
                raise RuntimeError('Seaward camera hold deviated from plan')
            frame['water_luma'] = float(native.region(array,REGIONS['water']).mean())
            frame['water_spatial_luma_std'] = float(native.region(array,REGIONS['water']).std())
            frame['sand_luma'] = float(native.region(array,REGIONS['dry_sand']).mean())
            frame['shore_black_pixels'] = int((native.region(array,REGIONS['shoreline']) < 40.).sum())
    first = [frame for frame in frames if 3.0 <= frame['elapsed_s'] < 3.7]
    hold = [frame for frame in frames if 5.6 <= frame['elapsed_s'] < 6.85]
    if len(first) < 2 or len(hold) < 4:
        raise RuntimeError('The early or settled seaward window has too few frames')
    record = {'adapter': adapter, 'frame_count': len(frames), 'max_sample_gap_s': float(max(gaps)),
        'first_water_luma': float(np.median([frame['water_luma'] for frame in first])),
        'settled_water_luma': float(np.median([frame['water_luma'] for frame in hold])),
        'settled_sand_luma': float(np.median([frame['sand_luma'] for frame in hold])),
        'settled_water_detail': float(np.median([frame['water_spatial_luma_std'] for frame in hold])),
        'settled_water_range': float(np.ptp([frame['water_luma'] for frame in hold])),
        'max_near_white_pct': max(frame['near_white_pct'] for frame in frames),
        'max_shore_black_pixels': max(frame.get('shore_black_pixels',0) for frame in frames)}
    write_json(folder/'frames.json',dict(record,frames=frames))
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n','-framerate','4',
                    '-i',str(folder/'frame-%03d.png'),'-c:v','libx264','-pix_fmt','yuv420p',
                    str(folder/'sampled-turn.mp4')], check=True)
    return record


def validate_turns(output):
    evidence = {}
    for scene in SCENES:
        evidence[scene] = {mode: turn(scene,package,output/f'{scene}-{mode}') for mode,package in MODES.items()}
        print('verified live exposure turns',scene,flush=True)
    write_json(output/'live-turns.json',evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','views','turn','walk','dimensions'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--mode',choices=MODES,default='exposure')
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare()
        return
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a simple fresh report suffix')
    require_identity()
    output = OUTPUT/f'{args.action}-{args.run}'
    if args.action in ('views','turn'):
        output.mkdir()
        {'views':validate_views,'turn':validate_turns}[args.action](output)
    else:
        output.mkdir(exist_ok=True)
        run = native.moving_walk if args.action=='walk' else native.renderer_dimensions
        run(MODES[args.mode],output/args.mode)


if __name__=='__main__':
    main()
