"""Audit the credited loop and compare a bounded westward extension of the surf zone."""

import argparse
import csv
import hashlib
import math
from pathlib import Path
import shutil
import wave

import numpy as np
from pyproj import Transformer
import rasterio

import check_m01_shore_audio as central


ROOT, SOURCE, route, west = central.ROOT, central.TARGET, central.route, central.west
NAME = 'FallRecoveryTrialM01CanopyRoot8SurfWest'
TARGET = ROOT / '.local' / NAME
OUTPUT = route.REPORTS / 'm01-shore-audio-west'
PLAN = OUTPUT / 'shoreline.json'
WATER = ROOT / 'data/raw/noaa_ccap_2021/water/kailua_water_window.tif'
ROUTE = central.root.reduced.OUTPUT / 'walk-radeon/candidate/frames.csv'
RAW = ROOT / 'data/raw/commons_sea_waves/Sea_waves.wav'
LOOP = ROOT / 'data/derived/surf_ambience/sea_waves_loop.wav'
SCRIPT = ROOT / 'unreal/trial_m01_west_shore_audio.py'
BASELINE_ARCHIVE = central.ARCHIVES['candidate']
ARCHIVE = ROOT / f'.local/package-{NAME}/Windows'
READY = central.root.ready


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seam_scan(path, expected):
    if digest(path) != expected:
        raise RuntimeError('The source or derived PCM differs from the credited waveform')
    with wave.open(str(path), 'rb') as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (2, 2, 48000):
            raise RuntimeError('Expected the prepared stereo 48 kHz int16 PCM')
        pcm = np.frombuffer(f.readframes(f.getnframes()), dtype='<i2').reshape(-1, 2).astype(float)
    delta = np.abs(np.diff(pcm, axis=0))
    acceleration = np.abs(np.diff(pcm, n=2, axis=0))
    join = np.abs(pcm[0] - pcm[-1])
    join_curvature = np.maximum(np.abs(pcm[-2] - 2*pcm[-1] + pcm[0]), np.abs(pcm[-1] - 2*pcm[0] + pcm[1]))
    envelope = {}
    cumulative = np.vstack(((0., 0.), np.cumsum(pcm * pcm, axis=0)))
    for ms in (20, 50, 200, 500):
        length = ms * 48
        center = np.arange(length, len(pcm)-length+1, 120)
        before = np.sqrt((cumulative[center]-cumulative[center-length])/length)
        after = np.sqrt((cumulative[center+length]-cumulative[center])/length)
        interior_db = abs(20.*np.log10(np.maximum(after,1.)/np.maximum(before,1.)))
        seam_rms = np.sqrt(np.mean(np.stack((pcm[-length:],pcm[:length]))**2, axis=1))
        seam_db = 20.*np.log10(np.maximum(seam_rms[1],1.)/np.maximum(seam_rms[0],1.))
        envelope[str(ms)] = dict(rms_before_after=seam_rms.tolist(), seam_rms_change_db=seam_db.tolist(),
                                 interior_abs_change_p90_db=np.percentile(interior_db,90,axis=0).tolist(),
                                 interior_abs_change_p99_db=np.percentile(interior_db,99,axis=0).tolist())
    return dict(sha256=expected, seconds=len(pcm)/48000., join_step=join.tolist(),
                interior_step_p99=np.percentile(delta, 99, axis=0).tolist(),
                join_second_difference=join_curvature.tolist(),
                interior_second_difference_p99=np.percentile(acceleration, 99, axis=0).tolist(),
                rms_windows_ms=envelope, clips=int(np.count_nonzero(abs(pcm) >= 32767)))


def digital_loop():
    return dict(raw=seam_scan(RAW, '8e6c5b89d13edd63660e835f5a86cf881424d687a128f980f6870529cabf66c6'),
                loop=seam_scan(LOOP, '911970600e5b8c1ca701251470508c73e120ddff63ca06d75b2ff2d7b18746ee'))


def classify(points):
    origin = west.read_json(ROOT / 'config/aoi.json')['origin_lon_lat']
    offset = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
    with rasterio.open(WATER) as r:
        xy = zip(*Transformer.from_crs(6634, r.crs, always_xy=True).transform(*(points + offset).T))
        return np.array([-1 if np.ma.is_masked(v[0]) else int(v[0]) for v in r.sample(xy, masked=True)])


def west_edge():
    with ROUTE.open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    run = west.read_json(ROUTE.parent / 'walk.json')
    if not run['passed'] or any(row['grounded'] != '1' or row['recoveries'] != '0' for row in rows):
        raise RuntimeError('Expected the exact grounded certified path')
    station = np.array([float(row['route_station_m']) for row in rows])
    positions = np.array([[float(row['east_m']), float(row['north_m'])] for row in rows])
    offsets = np.arange(0, 150.5, .5)
    transects = []
    for s in range(0, 361, 30):
        i, a, b = np.searchsorted(station, [s, max(0, s-18), s+18])
        tangent = positions[b] - positions[a]
        normal = np.array([-tangent[1], tangent[0]]) / np.linalg.norm(tangent)
        transects.append(positions[i] + offsets[:, None] * normal)
    values = classify(np.concatenate(transects)).reshape(len(transects), len(offsets))
    result, excluded = [], []
    for s, grid, samples in zip(range(0, 361, 30), transects, values):
        first = next(j for j in range(1, len(offsets)-45) if samples[j-1] == 0 and np.all(samples[j:j+45] == 1))
        if not np.all(samples[:first] == 0):
            excluded.append(dict(station_m=s, note='short classified water crossing before connected open-water run'))
            continue
        result.append(dict(station_m=s, e_n=grid[first].tolist(), route_distance_m=float(offsets[first])))
    if len(result) < 12 or result[-1]['station_m'] < 330:
        raise RuntimeError('Insufficient adjacent source-supported wet/dry open-shore samples')
    return result, excluded


def powers(points, preset):
    center, axis = np.asarray(preset['center']), np.asarray(preset['axis'])
    p = np.asarray(points) - center
    half = preset['total_half_length_m'] - preset['radius_m']
    projected = np.clip(p @ axis, -half, half)
    distance = np.linalg.norm(p - projected[:, None] * axis, axis=1)
    return preset['floor_db'] * np.clip((distance-preset['radius_m'])/preset['falloff_m'], 0., 1.)


def fit():
    prior = west.read_json(central.PLAN)
    edge, excluded = west_edge()
    shore = np.array([v['e_n'] for v in edge] + prior['line'])
    source = west.read_json(central.OUTPUT / 'reopen.json')['test_cases']['day']
    control = np.array([[v['e'], v['n']] for v in source.values()])
    expected = np.array([v['db'] for v in source.values()])
    offsets, radii = np.meshgrid(np.arange(45., 122., .5), np.arange(20., 34.5, .5))
    offsets, radii = offsets.ravel(), radii.ravel()
    best = None
    for heading in np.arange(-.63, -.42, .001):
        axis = np.array([math.cos(heading), math.sin(heading)])
        normal = np.array([-axis[1], axis[0]])
        offshore = abs(shore @ normal - offsets[:, None]) - radii[:, None]
        inland = abs(control @ normal - offsets[:, None]) - radii[:, None]
        loss = prior['floor_db'] * np.clip(offshore / prior['falloff_m'], 0., 1.)
        gain = prior['floor_db'] * np.clip(inland / prior['falloff_m'], 0., 1.)
        eligible = (loss.min(axis=1) >= -1.8) & (np.max(abs(gain-expected), axis=1) <= .95)
        if not eligible.any():
            continue
        ranked = np.where(eligible, radii + .15 * np.max(abs(gain-expected), axis=1), np.inf)
        idx = np.argmin(ranked)
        if best is None or ranked[idx] < best[0]:
            best = (ranked[idx], axis, normal * offsets[idx], radii[idx])
    if best is None:
        raise RuntimeError('A single bounded capsule cannot preserve central gain and cover this measured strand')
    _, axis, perp, r = best
    along = shore @ axis
    center = perp + axis * (along.min()+along.max()) / 2.
    plan = dict(center=center.tolist(), axis=axis.tolist(), radius_m=float(r), falloff_m=prior['falloff_m'],
                floor_db=prior['floor_db'], total_half_length_m=float((along.max()-along.min())/2. + r))
    predicted = powers(shore, plan)
    if predicted.min() < -1.81 or max(abs(powers(control, plan)-expected)) > .97:
        raise RuntimeError('The finite capsule endcaps failed the fit checks')
    return dict(plan=plan, prior=prior, ccap_sha256=digest(WATER), walk_sha256=digest(ROUTE), west_edge=edge,
                skipped_transects=excluded, old_db=powers(shore, prior).tolist(), trial_db=predicted.tolist(),
                center_controls=source, central_baseline_expected_db=expected.tolist())


def clone():
    central.guard()
    record = west.read_json(central.OUTPUT / 'reopen.json')
    if west.hashes(SOURCE) != record['maps'] or any(path.exists() for path in (OUTPUT, TARGET)):
        raise RuntimeError('Start with the verified central surf maps and a fresh trial directory')
    audit = fit()
    audio = digital_loop()
    OUTPUT.mkdir()
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for directory in ('Config', 'Content', 'Build', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / directory, TARGET / directory,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    files = central.central.files(SOURCE)
    if central.central.files(TARGET) != files:
        raise RuntimeError('The fresh clone differs from the verified source')
    west.write_json(PLAN, audit)
    west.write_json(OUTPUT / 'loop-digital.json', audio)
    west.write_json(OUTPUT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), maps=record['maps'], files=files))


def guard(fresh=False):
    r = west.read_json(OUTPUT / 'clone.json')
    current = central.central.files(TARGET)
    if not fresh:
        for scene, path in route.MAPS.items():
            if path.as_posix() not in current:
                raise RuntimeError('Expected both candidate maps')
            current[path.as_posix()] = r['maps'][scene]
    if (r['source'] != str(SOURCE) or r['target'] != str(TARGET) or central.central.files(SOURCE) != r['files']
            or current != r['files']):
        raise RuntimeError('An original asset or non-map candidate asset changed')
    return r


def call(editor, action, *args):
    READY(lambda: editor.python(f'import runpy; wet=runpy.run_path({str(SCRIPT)!r}); '
                                f'wet[{action!r}](*{[str(TARGET),str(PLAN),*args]!r})'))


def maps(port, install):
    before = guard(fresh=install)
    editor = central.root.reduced.density.motion.Editor(TARGET / 'Sanctuary.uproject', port)
    if not install:
        saved = west.read_json(OUTPUT / 'install.json')
        if west.hashes(TARGET) != saved['maps'] or editor.identity['processId'] == saved['editor']['processId']:
            raise RuntimeError('Expected the two saved maps in a fresh isolated editor')
    cases = {}
    for scene in central.SCENES:
        READY(lambda: route.load(editor, scene))
        label = 'install' if install else 'reopen'
        path = OUTPUT / f'{scene}-{label}.json'
        call(editor, 'install' if install else 'inspect', route.LEVELS[scene], str(path))
        evidence = west.read_json(path)
        cases[scene] = evidence['case']
        if not install and evidence != west.read_json(OUTPUT / f'{scene}-install.json'):
            raise RuntimeError('Reopened normal/grounded audio probes differ from installed results')
        print(scene, evidence['case'], flush=True)
    guard()
    saved_maps = west.hashes(TARGET)
    if cases['day'] != cases['morning'] or any(saved_maps[k] == v for k,v in before['maps'].items()):
        raise RuntimeError('The two isolated maps must agree and save a distinct emitter placement')
    west.write_json(OUTPUT / ('install.json' if install else 'reopen.json'),
                    dict(editor=editor.identity, maps=saved_maps, test_cases=cases))


def listen(scene, mode):
    # Reuse the existing package, grounded camera and Windows session harness
    # with only the isolated paths and the three west-study stations substituted.
    central.OUTPUT = OUTPUT
    central.TARGET = TARGET
    central.SOURCE = SOURCE
    central.ARCHIVES = {'baseline': BASELINE_ARCHIVE, 'candidate': ARCHIVE}
    central.guard = guard
    central.launch(mode, scene, True, 0.)


def compare():
    evidence = {}
    for scene in central.SCENES:
        reopened = west.read_json(OUTPUT / f'{scene}-reopen.json')
        levels = {mode: west.read_json(OUTPUT / central.session_folder(mode, scene, True).name / 'audio.json')['windows']
                  for mode in ('baseline', 'candidate')}
        rows = {}
        for label, p in reopened['case'].items():
            observed = levels['candidate'][label]['p95_peak_dbfs'] - levels['baseline'][label]['p95_peak_dbfs']
            expected = p['trial_db'] - p['prior_db']
            if abs(observed-expected) > 1.:
                raise RuntimeError(f'Windows session output and native gain differ at {scene} {label}')
            rows[label] = dict(observed_db=observed, expected_db=expected, station=p)
        evidence[scene] = dict(relative=rows, p95_levels=levels)
    west.write_json(OUTPUT / 'standalone-comparison.json', evidence)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'install', 'verify', 'listen', 'compare'))
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--scene', choices=central.SCENES)
    parser.add_argument('--mode', choices=('baseline', 'candidate'))
    options = parser.parse_args()
    if options.action == 'clone':
        clone()
    elif options.action in ('install', 'verify'):
        maps(options.port, options.action == 'install')
    elif options.action == 'compare':
        compare()
    elif options.scene and options.mode:
        listen(options.scene, options.mode)
    else:
        parser.error('Provide the scene and mode for standalone QA')
