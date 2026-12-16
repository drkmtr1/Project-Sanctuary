"""Measure stable sky and land windows in the native atmosphere and cloud controls."""

import argparse
import re

import numpy as np

import check_m01_atmosphere_depth as trial
from check_m01_dry_wedge_lighting import read_image


SKY = {'ridge': (.19, .12, .81, .30), 'mokulua': (.17, .13, .82, .27), 'popoia': (.17, .13, .83, .32)}
RIDGE = {'pale_band': (.24, .46, .94, .55), 'upper_slope': (.57, .34, .90, .43),
         'foreground_sand': (.37, .62, .81, .78)}
SAFE_FOREGROUND = (.11, .75, .89, .85)
LUMA = np.array([.2126, .7152, .0722])


def image(folder, capture):
    name = capture['frame']['image']
    if not re.fullmatch(r'[A-Za-z0-9_-]+\.png', name):
        raise RuntimeError('Unexpected native capture filename')
    value = read_image(folder / name).astype(float)
    height, width = value.shape[:2]
    if [width, height] != capture['frame']['dimensions_px']:
        raise RuntimeError('Native screenshot dimensions differ from the verified receipt')
    return value


def window(rgb, box):
    height, width = rgb.shape[:2]
    l, t, r, b = box
    return rgb[int(t * height):int(b * height), int(l * width):int(r * width)]


def compare_crop(base, test, box):
    a, b = (window(image, box) for image in (base, test))
    y1, y2 = a @ LUMA, b @ LUMA
    return {'median_absolute_rgb_delta': float(np.median(np.abs(b - a))),
            'median_luma_delta': float(np.median(y2 - y1)),
            'baseline_luma_std': float(np.std(y1)), 'test_luma_std': float(np.std(y2)),
            'baseline_median_blue_minus_red': float(np.median(a[:, :, 2] - a[:, :, 0])),
            'test_median_blue_minus_red': float(np.median(b[:, :, 2] - b[:, :, 0]))}


def isolate(folder):
    proof = trial.WEST.read_json(folder / 'complete.json')['results']
    baseline = image(folder, proof['baseline']['frames']['ridge'])
    return {mode: {name: compare_crop(baseline, image(folder, result['frames']['ridge']), box)
                   for name, box in RIDGE.items()}
            for mode, result in proof.items() if mode != 'baseline'}


def cloud_metrics(folder):
    proof = trial.WEST.read_json(folder / 'complete.json')
    if not proof['frozen_camera_and_world_time']:
        raise RuntimeError('Expected the paired paused-world camera run')
    result = {}
    for scene, sites in proof['results'].items():
        result[scene] = {}
        for site, frames in sites.items():
            pixels = {name: image(folder, frame) for name, frame in frames.items()}
            result[scene][site] = {
                mode: {'sky': compare_crop(pixels['baseline'], data, SKY[site]),
                       'lower_surface': compare_crop(pixels['baseline'], data, SAFE_FOREGROUND)}
                for mode, data in pixels.items() if mode != 'baseline'}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--isolation', required=True)
    parser.add_argument('--cloud', action='append', required=True)
    args = parser.parse_args()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', name) for name in [args.isolation, *args.cloud]):
        parser.error('Use existing simple report labels')
    result = {'aerial_perspective': isolate(trial.REPORT / args.isolation),
              'cloud_tests': {name: cloud_metrics(trial.REPORT / name) for name in args.cloud},
              'limitations': 'Screen-space tone-mapped RGB statistics in matched camera crops. '
                             'Sky-blue-minus-red and luma contrast are descriptive, not cloud-cover estimates.'}
    trial.WEST.write_json(trial.REPORT / 'paired-render-measures.json', result)


if __name__ == '__main__':
    main()
