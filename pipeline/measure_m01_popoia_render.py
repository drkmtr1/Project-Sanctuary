"""Measure the Popoiʻa render change inside its projected source geometry."""

import argparse
import json
import re
import sys

import numpy as np
from rasterio.features import rasterize
import shapely

from audit_m01_popoia import COARSE, HIGH, LOW, ROOT, read_mesh

sys.path.insert(0, str(ROOT / 'scripts'))
from check_m01_dry_wedge_lighting import read_image


LUMA = np.array([.2126, .7152, .0722], dtype=np.float32)
WAVE_ENVELOPE_EXCLUSION_M = .95


def projected_mask(triangles, pose, shape):
    height, width = shape[:2]
    direction, pitch, fov = np.radians(pose[3:])
    forward = np.array([np.sin(direction)*np.cos(pitch), np.cos(direction)*np.cos(pitch), np.sin(pitch)])
    right = np.array([np.cos(direction), -np.sin(direction), 0.])
    up = np.cross(right, forward)
    rel = triangles - np.asarray(pose[:3])
    depth = rel @ forward
    include = (depth > 0.).all(axis=1)
    if not include.any():
        return np.zeros((height, width), dtype=bool)
    rel, depth = rel[include], depth[include]
    focal = .5 * width / np.tan(.5 * fov)
    pixels = np.stack((width*.5 + focal * (rel @ right) / depth,
                       height*.5 - focal * (rel @ up) / depth), axis=-1)
    polygons = shapely.polygons(pixels)
    visible = shapely.intersects(polygons, shapely.box(0, 0, width, height))
    if not visible.any():
        return np.zeros((height, width), dtype=bool)
    return rasterize(((shape, 1) for shape in polygons[visible] if shape.area > 1.e-8),
                     out_shape=(height, width)).astype(bool)


def evidence(mask, stock, same, rocky):
    if not mask.any():
        return None
    original, roundtrip, trial = [pixels[mask].astype(np.float32) for pixels in (stock, same, rocky)]
    return {
        'pixels': int(mask.sum()),
        'original_to_same_material_mean_abs_rgb': float(np.abs(original - roundtrip).mean()),
        'same_material_to_rock_mean_abs_rgb': float(np.abs(roundtrip - trial).mean()),
        'mean_luma': [float((value @ LUMA).mean()) for value in (original, roundtrip, trial)],
        'mean_rgb': [value.mean(axis=0).tolist() for value in (original, roundtrip, trial)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use the existing simple report label')
    output = ROOT / 'reports/local/m01-popoia-rock' / args.run
    receipt = json.loads((output / 'complete.json').read_text(encoding='utf-8'))
    vertices, faces = read_mesh(COARSE)
    triangles = vertices[faces]
    xy = triangles[:, :, :2]
    inside = ((xy.min(axis=1) >= LOW) & (xy.max(axis=1) <= HIGH)).all(axis=1)
    dry = (triangles[:, :, 2] > WAVE_ENVELOPE_EXCLUSION_M).all(axis=1)
    assert inside.sum() == receipt['geometry']['island_faces']
    geometry = triangles[inside & dry]
    result = {}
    for scene, group in receipt['results'].items():
        original, same, trial = [group['runs'][mode][0]['captures'] for mode in ('original', 'roundtrip', 'rock')]
        for name, data in original.items():
            shots = (data, same[name.replace('-original-', '-roundtrip-')], trial[name.replace('-original-', '-rock-')])
            before, unchanged, after = [read_image(output / frame['frame']['image']) for frame in shots]
            assert before.shape == unchanged.shape == after.shape
            mask = projected_mask(geometry, data['pose']['camera'], before.shape)
            dry_pixels = evidence(mask, before, unchanged, after)
            if '-central-' not in name and (not dry_pixels or dry_pixels['pixels'] < 25):
                raise RuntimeError(f'Projection did not find the visible component in {name}')
            other = evidence(~mask, before, unchanged, after)
            result[name.replace('-original-', '-')] = {'projected_dry_island': dry_pixels, 'other_pixels': other}
    with (output / 'image-audit.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
