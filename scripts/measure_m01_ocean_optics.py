"""Measure matched offshore, shallows, and dry-sand regions in native renders."""

import argparse
import re

import numpy as np

from analyze_m01_waterline_motion import frame_scores, strongest
from check_m01_dry_wedge_lighting import read_image
from stage_m01_ocean_optics import REPORT, northwest


# Fixed normalized crop boxes (left, top, right, bottom) selected on the baseline renders.
REGIONS = {
    'lanikai': {'offshore': (.09,.45,.34,.59), 'shallows': (.30,.745,.34,.77), 'dry': (.71,.81,.87,.94)},
    'spawn': {'offshore': (.08,.53,.31,.605), 'shallows': (.41,.78,.54,.92), 'dry': (.86,.79,.96,.94)},
    'owner': {'offshore': (.10,.32,.40,.40), 'shallows': (.40,.71,.53,.83), 'dry': (.85,.69,.95,.82)},
}
CONTACT = {
    'day-lanikai': ((0,.77),(.39,.61),(.77,.48),(1,.46),(1,.68),(.53,.81),(0,.95)),
    'morning-owner': ((0,.70),(.46,.42),(.68,.305),(.81,.43),(.69,.63),(.50,.91),(.19,1),(0,1)),
}


def region(rgb, box):
    height, width = rgb.shape[:2]
    left, top, right, bottom = (round(x * dim) for x, dim in zip(box, (width, height, width, height)))
    return rgb[top:bottom, left:right].astype(np.float32)


def stats(rgb):
    luma = rgb @ np.array([.2126,.7152,.0722], dtype=np.float32)
    return {'mean_rgb': rgb.mean(axis=(0,1)).tolist(), 'mean_luma': float(luma.mean()),
            'blue_minus_green': float((rgb[...,2] - rgb[...,1]).mean()), 'dark_below_40': int((luma < 40).sum())}


def pair_times(baseline, trial):
    pairs = [(a, min(trial, key=lambda b: abs(a['world_seconds'] - b['world_seconds']))) for a in baseline]
    selected = [(a,b) for a,b in pairs if abs(a['world_seconds'] - b['world_seconds']) <= .12]
    if not selected:
        raise RuntimeError('The live comparison has no close world-time samples')
    key = 'strong_dark_4px_cells'
    return {'pairs': len(selected), 'max_offset_s': max(abs(a['world_seconds']-b['world_seconds']) for a,b in selected),
            'strong_dark_increases': sum(b[key] > a[key] for a,b in selected),
            'strong_dark_decreases': sum(b[key] < a[key] for a,b in selected),
            'median_delta_strong_dark_cells': float(np.median([b[key]-a[key] for a,b in selected]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='matched-radeon')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use the existing simple renderer report label')
    output = REPORT / args.run
    receipt = northwest.west.read_json(output / 'complete.json')
    evidence = {}
    if args.live:
        samples = {}
        for name in receipt['views']:
            metadata = northwest.west.read_json(output / f'{name}.json')
            mask = CONTACT[name.rsplit('-',1)[0]]
            counts = frame_scores(output / name, metadata['frames'], mask)
            samples[name] = counts
            evidence[name] = {'frames': len(counts), 'seconds': metadata['sampled_seconds'],
                'largest_gap_s': metadata['max_frame_gap_s'], 'contact_region': mask,
                'dark_pixel_metrics': strongest(counts, output, output / name)}
        pairing = {site: pair_times(samples[f'{site}-baseline'], samples[f'{site}-trial']) for site in CONTACT}
        northwest.west.write_json(output / 'water-contact-comparison.json', {'views': evidence, 'world_time_pairs': pairing})
        return
    for scene in receipt['results']:
        for view, boxes in REGIONS.items():
            site = f'{scene}-{view}'
            a, b = [read_image(output / f'{site}-{mode}.png') for mode in ('baseline', 'trial')]
            if a.shape != b.shape:
                raise RuntimeError(f'Unmatched frame dimensions at {site}')
            evidence[site] = {}
            for area, box in boxes.items():
                before, after = region(a, box), region(b, box)
                baseline, trial = stats(before), stats(after)
                evidence[site][area] = {'bounds_normalized': box, 'baseline': baseline, 'trial': trial,
                    'delta_blue_minus_green': trial['blue_minus_green'] - baseline['blue_minus_green'],
                    'delta_luma': trial['mean_luma'] - baseline['mean_luma'],
                    'mean_abs_rgb_difference': float(np.abs(before - after).mean())}
    northwest.west.write_json(output / 'optical-pixel-comparison.json', evidence)


if __name__ == '__main__':
    main()
