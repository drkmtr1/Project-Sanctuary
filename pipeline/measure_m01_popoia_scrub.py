"""Measure original, rocky, and scrub colors against the projected eligible faces."""

import argparse
import json
import re

import numpy as np

from build_m01_popoia_scrub_mask import COARSE, REPORT, read_mesh
from measure_m01_popoia_render import LUMA, projected_mask, read_image
from measure_m01_water_roughness import matched_samples


def pixel_comparison(a, b, mask):
    if not mask.any():
        return None
    before, after = a[mask].astype(np.float32), b[mask].astype(np.float32)
    x, y = before @ LUMA, after @ LUMA
    return {
        'pixels': int(mask.sum()), 'mean_abs_rgb_difference': float(np.abs(before - after).mean()),
        'mean_luma': [float(x.mean()), float(y.mean())],
        'p05_luma': [float(np.percentile(x, 5)), float(np.percentile(y, 5))],
        'mean_green_minus_red': [float(v[:, 1].mean() - v[:, 0].mean()) for v in (before, after)],
        'luma_below_40': [int((v < 40.).sum()) for v in (x, y)],
    }


def regions_for(triangles, eligible, pose, shape):
    dry = (triangles[:, :, 2] > .95).all(axis=1)
    scrub = projected_mask(triangles[dry & eligible], pose, shape)
    rock = projected_mask(triangles[dry & ~eligible], pose, shape)
    return {'eligible_dry': scrub, 'other_dry_rock_only': rock & ~scrub, 'rest_of_frame': ~(rock | scrub)}


def live_result(output, scene, first, second, triangles, eligible):
    first_mode, a = first
    second_mode, b = second
    pairs = matched_samples(a['frames'], b['frames'])
    if len(pairs) < .60 * min(len(a['frames']), len(b['frames'])):
        raise RuntimeError(f'Too few close world-time matches for {scene}: {first_mode}, {second_mode}')
    folder_a = output / f'{scene}-{first_mode}-island-live'
    folder_b = output / f'{scene}-{second_mode}-island-live'
    img = read_image(folder_a / pairs[0][1])
    mask = regions_for(triangles, eligible, a['before']['camera'], img.shape)['eligible_dry']
    changes = []
    for _, p, q in pairs:
        changes.append(pixel_comparison(read_image(folder_a / p), read_image(folder_b / q), mask))
    return {'pairs': pairs, 'count': len(pairs), 'max_offset_s': max(p[0] for p in pairs),
            'largest_capture_gap_s': max(a['max_frame_gap_s'], b['max_frame_gap_s']),
            'median_luma_change': float(np.median([v['mean_luma'][1] - v['mean_luma'][0] for v in changes])),
            'median_green_minus_red_change': float(np.median([v['mean_green_minus_red'][1] - v['mean_green_minus_red'][0]
                                                             for v in changes])),
            'maximum_luma_below_40': [max(v['luma_below_40'][i] for v in changes) for i in (0, 1)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple completed report label')
    output = REPORT / args.run
    receipt = json.loads((output / 'complete.json').read_text(encoding='utf-8'))
    mask = json.loads((REPORT / 'mask/mask-receipt.json').read_text(encoding='utf-8'))
    v, f = read_mesh(COARSE)
    triangles = v[f]
    low, high = mask['component_selection_EN_m']
    xy = triangles[:, :, :2]
    island = triangles[((xy.min(axis=1) >= low) & (xy.max(axis=1) <= high)).all(axis=1)]
    signatures = {tuple(tuple(v) for v in face) for face in mask['scrub_face_signatures_ue_cm_0_01']}
    eligible = np.array([tuple(sorted(tuple(v) for v in face)) in signatures
                         for face in np.rint(island * [10000., -10000., 10000.]).astype(int).tolist()])
    assert eligible.sum() == receipt['geometry']['scrub_faces']
    result = {}
    for scene, data in receipt['results'].items():
        runs = {mode: batch[0] for mode, batch in data['runs'].items()}
        fixed = {}
        for name, old in runs['original']['captures'].items():
            images = {mode: read_image(output / run['captures'][name.replace('-original-', f'-{mode}-')]['frame']['image'])
                      for mode, run in runs.items()}
            regions = regions_for(island, eligible, old['pose']['camera'], images['original'].shape)
            fixed[name.replace('-original-', '-')] = {
                f'{a}_to_{b}': {label: pixel_comparison(images[a],images[b],region) for label,region in regions.items()}
                for a,b in (('original', 'rock'), ('rock', 'scrub'))
            }
        live = {}
        for a, b in (('original', 'rock'), ('rock', 'scrub')):
            live_data = [(mode, runs[mode]['live']) for mode in (a, b)]
            live[f'{a}_to_{b}'] = live_result(output, scene, *live_data, island, eligible)
        result[scene] = {'fixed': fixed, 'live': live}
    with (output / 'scrub-image-audit.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
