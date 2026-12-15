"""Summarize visible reflection contrast and compare sampled live native water."""

import argparse
import re
import numpy as np

from check_m01_dry_wedge_lighting import read_image
from measure_m01_ocean_optics import REGIONS, region
from stage_m01_ocean_optics import ROOT, northwest


REPORT = ROOT / 'reports/local/m01-water-roughness'
LUMA = np.array([.2126, .7152, .0722], dtype=np.float32)
LANIKAI = {
    'streak': (.432, .639, .568, .674),
    'streak_adjacent_water': (.333, .639, .425, .674),
    'moku_nui_reflection': (.43, .440, .61, .520),
    'moku_nui_adjacent_water': (.26, .440, .40, .520),
    'moku_iki_reflection': (.83, .440, .95, .520),
    'moku_iki_adjacent_water': (.71, .440, .81, .520),
}
BOXES = {'lanikai': LANIKAI, 'owner': REGIONS['owner']}


def measure(image, site):
    measurements = {}
    for name, box in BOXES[site].items():
        rgb = region(image, box)
        luma = rgb @ LUMA
        measurements[name] = {
            'mean': float(luma.mean()), 'p05': float(np.percentile(luma, 5)),
            'dark_pixels_below_40': int((luma < 40).sum()),
        }
    if site == 'lanikai':
        for name, reference in {
            'moku_nui_reflection': 'moku_nui_adjacent_water',
            'moku_iki_reflection': 'moku_iki_adjacent_water',
            'streak': 'streak_adjacent_water',
        }.items():
            measurements[name]['dark_contrast'] = measurements[reference]['mean'] - measurements[name]['mean']
    return measurements


def compare(a, b, site):
    if a.shape != b.shape:
        raise RuntimeError(f'Render dimensions differed for {site}')
    return {
        'dims': list(reversed(a.shape[:2])), 'baseline': measure(a, site), 'trial': measure(b, site),
        'mean_abs_rgb_difference': {name: float(np.abs(region(a, box) - region(b, box)).mean())
                                    for name, box in BOXES[site].items()},
    }


def matched_samples(a, b, tolerance=.12):
    offsets = [(abs(x['world_seconds'] - y['world_seconds']), i, j)
               for i, x in enumerate(a) for j, y in enumerate(b)]
    used_a, used_b, pairs = set(), set(), []
    for gap, i, j in sorted(offsets):
        if gap > tolerance:
            break
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            pairs.append((gap, a[i]['image'], b[j]['image']))
    return pairs


def live_stats(output, name, a, b, site):
    pairs = matched_samples(a['frames'], b['frames'])
    if len(pairs) < min(a['frame_count'], b['frame_count']) * .70:
        raise RuntimeError(f'Insufficient matched wave-clock observations for {name}: {len(pairs)}')
    images = [
        compare(read_image(output / f'{name}-baseline-live' / first),
                read_image(output / f'{name}-trial-live' / second), site)
        for _, first, second in pairs
    ]
    deltas = {}
    for key in BOXES[site]:
        deltas[key] = {
            metric: [x['trial'][key][metric] - x['baseline'][key][metric] for x in images]
            for metric in images[0]['baseline'][key]
        }
        deltas[key]['mean_abs_rgb_difference'] = [x['mean_abs_rgb_difference'][key] for x in images]
    return {
        'dims': images[0]['dims'], 'pair_count': len(pairs), 'pairs': pairs,
        'max_offset_s': max(gap for gap, _, _ in pairs),
        'max_sample_gap_s': max(a['max_frame_gap_s'], b['max_frame_gap_s']),
        'median_deltas': {key: {metric: float(np.median(values)) for metric, values in row.items()}
                          for key, row in deltas.items()},
        'p05_luma_increase_pairs': {key: sum(v > 0 for v in row['p05']) for key, row in deltas.items()},
        'max_dark_pixels_below_40': {mode: {key: max(frame[mode][key]['dark_pixels_below_40'] for frame in images)
                                          for key in BOXES[site]} for mode in ('baseline', 'trial')},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use the existing simple report label')
    output = REPORT / args.run
    receipt = northwest.west.read_json(output / 'complete.json')
    result = {'fixed': {}, 'live': {}, 'profiling': {}}
    for scene, groups in receipt['results'].items():
        baseline, trial = groups['baseline'][0], groups['trial'][0]
        for name, frame in baseline['fixed'].items():
            site = name.split('-')[1]
            target_name = name.replace('-baseline-', '-trial-')
            other = trial['fixed'][target_name]['frame']['image']
            result['fixed'][name.replace('-baseline-', '-')] = compare(
                read_image(output / frame['frame']['image']), read_image(output / other), site)
        for site in BOXES:
            name = f'{scene}-{site}'
            result['live'][name] = live_stats(output, name, baseline['live'][f'{name}-baseline-live'],
                                               trial['live'][f'{name}-trial-live'], site)
        if scene == 'day':
            for site in BOXES:
                result['profiling'][site] = {mode: [run['gpu'][site] for run in runs]
                                               for mode, runs in groups.items()}
    northwest.west.write_json(output / 'roughness-comparison.json', result)


if __name__ == '__main__':
    main()
