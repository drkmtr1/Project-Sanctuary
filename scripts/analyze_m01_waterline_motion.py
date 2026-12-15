"""Scan each lossless timed waterline sample and extract visually reviewable outliers."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np

from stage_m01_daylight_50 import write_json


REGIONS = {
    'owner-e216': [[.015,.17],[.50,.12],[.73,.105],[.78,.21],[.70,.40],[.62,.61],[.54,.86],[.20,.86],[.015,.79]],
    'owner-e216-down': [[.015,.105],[.77,.105],[.75,.24],[.68,.44],[.58,.73],[.015,.70]],
    'contact-e216': [[.015,.28],[.50,.23],[.985,.25],[.985,.90],[.015,.90]],
    'e176-shallows': [[.015,.20],[.44,.13],[.62,.105],[.89,.10],[.985,.15],[.985,.87],[.015,.87]],
    'e462-east': [[.015,.38],[.33,.32],[.60,.314],[.70,.36],[.65,.46],[.45,.48],[.35,.64],[.15,.76],[.015,.76]],
    'e145-morning': [[.015,.34],[.30,.39],[.64,.42],[.97,.55],[.985,.92],[.40,.94],[.015,.71]],
}


def polygon_mask(width, height, corners):
    y,x = np.mgrid[:height,:width]
    x = (x+.5)/width
    y = (y+.5)/height
    inside = np.zeros((height, width), dtype=bool)
    for (x0,y0),(x1,y1) in zip(corners, [*corners[1:], corners[0]]):
        if y0 != y1:
            inside ^= ((y0 > y) != (y1 > y)) & (x < (x1-x0)*(y-y0)/(y1-y0)+x0)
    return inside


def blur(values, radius):
    padded = np.pad(values, radius, mode='edge')
    integral = np.pad(padded, ((1,0),(1,0))).cumsum(axis=0).cumsum(axis=1)
    side = radius*2+1
    return (integral[side:,side:] - integral[:-side,side:] - integral[side:,:-side] + integral[:-side,:-side]) / side**2


def score(gray, mask, previous):
    stride = 4
    h,w = [n - n % stride for n in gray.shape]
    low = gray[:h,:w].reshape(h//stride,stride,w//stride,stride).mean(axis=(1,3))
    lowmask = mask[1:h:stride, 1:w:stride]
    contrast = blur(low, 14) - low
    strong_dark = (low < 130.) & (contrast >= 32.) & lowmask
    sudden_dark = (low < 130.) & ((previous - low) > 30.) & lowmask if previous is not None else np.zeros_like(lowmask)
    return {'near_black_pixels': int(((gray < 40) & mask).sum()),
            'strong_dark_4px_cells': int(strong_dark.sum()),
            'sudden_dark_4px_cells': int(sudden_dark.sum())}, low


def frame_scores(direct, frames, corners):
    width,height = frames[0]['dimensions_px']
    file_pattern = direct / '%04d.png'
    if any(row['dimensions_px'] != [width,height] or row['image'] != f'{i:04d}.png' for i,row in enumerate(frames)):
        raise RuntimeError('Viewport geometry or file sequence changed mid-recording')
    mask = polygon_mask(width, height, corners)
    previous = None
    result = []
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', str(file_pattern),
               '-vf', 'scale=in_range=full:out_range=full', '-pix_fmt', 'gray', '-f', 'rawvideo', '-']
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        for row in frames:
            data = process.stdout.read(width*height)
            if len(data) != width*height:
                raise RuntimeError(f'Could not decode a lossless readback at {row["image"]}')
            summary, previous = score(np.frombuffer(data,dtype=np.uint8).reshape(height,width), mask, previous)
            result.append(dict(image=row['image'], world_seconds=row['world_seconds'], **summary))
        if process.stdout.read(1) or process.wait(timeout=10) != 0:
            raise RuntimeError('Unexpected decoded PNG frame count or status')
    return result


def strongest(rows, output, direct):
    result = {}
    for key in ('near_black_pixels', 'strong_dark_4px_cells', 'sudden_dark_4px_cells'):
        highest = sorted(rows, key=lambda row: row[key], reverse=True)
        best = [row for row in highest if row[key] > 0][:5]
        result[key] = {'maximum': highest[0][key], 'positive_frames': sum(row[key] > 0 for row in rows), 'highest': best}
        if best:
            shutil.copyfile(direct / best[0]['image'], output / f'{direct.name}-{key}.png')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--regions', type=Path)
    args = parser.parse_args()
    directory = args.run.resolve(strict=True)
    names = json.loads((directory / 'complete.json').read_text(encoding='utf-8'))['views']
    regions = (json.loads(args.regions.read_text(encoding='utf-8')) if args.regions
               else {name: REGIONS[name] for name in names})
    calculated = directory / 'analysis'
    calculated.mkdir()
    summary = {}
    for name, corners in regions.items():
        metadata = json.loads((directory / f'{name}.json').read_text(encoding='utf-8'))
        scores = frame_scores(directory / name, metadata['frames'], corners)
        write_json(calculated / f'{name}.json', scores)
        summary[name] = {'checked_frames': len(scores), 'region': corners, 'scores': strongest(scores, calculated, directory / name)}
        print(name, {key: row['maximum'] for key,row in summary[name]['scores'].items()}, flush=True)
    write_json(calculated / 'summary.json', {
        'views': summary,
        'method': 'Image heuristics rank decoded original viewport frames inside fixed screen regions. '
                  'The counts also include legitimate shadows and ordinary wave effects. Review ranked frames and sampled clips.',
        'timing': 'The largest unsampled gap can miss shorter artifacts. Fixed sights are not evidence for the whole coast.',
    })


if __name__ == '__main__':
    main()
