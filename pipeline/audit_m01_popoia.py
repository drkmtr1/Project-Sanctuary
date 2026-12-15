"""Identify the detached Popoiʻa triangles and compare their source coverage."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer
import rasterio

from build_lanikai_shore_smooth_experiment import read_mesh


ROOT = Path(__file__).resolve().parents[1]
COARSE = ROOT / 'data/derived/noaa_e760_open_shore_continuous_trial_coupled/coast_5m_cutout.obj'
TILES = ROOT / 'data/raw/noaa_10335/tiles'
CANOPY = ROOT / 'data/raw/noaa_ccap_2021/kailua_canopy_window.tif'
MARKER_WGS84 = (-157.7205849, 21.3997362)
CAMERA = (190., 0.)
LOW = np.array([585., 245.])
HIGH = np.array([732., 372.])


def tile_values(samples):
    heights = np.full(len(samples), np.nan)
    sources = []
    for path in sorted(TILES.glob('*.tif')):
        with rasterio.open(path) as tile:
            left, bottom, right, top = tile.bounds
            mask = ((samples[:, 0] >= left) & (samples[:, 0] < right)
                    & (samples[:, 1] > bottom) & (samples[:, 1] <= top))
            if not mask.any():
                continue
            crs = CRS.from_wkt(tile.crs.to_wkt())
            assert [part.to_epsg() for part in crs.sub_crs_list] == [6634, 5703], path
            assert tile.res == (.5, .5), path
            for index, value in zip(np.flatnonzero(mask), tile.sample(samples[mask], masked=True)):
                if not np.ma.is_masked(value[0]):
                    assert not math.isfinite(heights[index]), 'Expected one NOAA source per sample'
                    heights[index] = float(value[0])
            with path.open('rb') as stream:
                sources.append({'file': path.name, 'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()})
    return heights, sources


def component_face_counts(faces, count):
    neighbors = [set() for _ in range(count)]
    for a, b, c in faces:
        neighbors[a].update((b, c))
        neighbors[b].update((a, c))
        neighbors[c].update((a, b))
    groups = np.full(count, -1, dtype=int)
    group = 0
    for node in range(count):
        if groups[node] >= 0:
            continue
        stack = [node]
        groups[node] = group
        while stack:
            for neighbor in neighbors[stack.pop()]:
                if groups[neighbor] < 0:
                    groups[neighbor] = group
                    stack.append(neighbor)
        group += 1
    return sorted(np.bincount(groups[faces[:, 0]]).tolist())


def canopy_coverage(points):
    with rasterio.open(CANOPY) as canopy:
        assert canopy.crs.to_epsg() == 32604 and canopy.res == (1., 1.)
        x, y = Transformer.from_crs(6634, canopy.crs, always_xy=True).transform(points[:, 0], points[:, 1])
        left, bottom, right, top = canopy.bounds
        assert ((x >= left) & (x < right) & (y > bottom) & (y <= top)).all()
        values = [int(sample[0]) for sample in canopy.sample(zip(x, y))]
    names = {0: 'class_zero', 1: 'mixed_forest', 2: 'scrub_or_shrub'}
    unique, counts = np.unique(values, return_counts=True)
    with CANOPY.open('rb') as stream:
        checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'file': str(CANOPY.relative_to(ROOT)), 'sha256': checksum,
            'nearest_centroid_counts': {names[int(value)]: int(count) for value, count in zip(unique, counts)},
            'limits': '2021 C-CAP canopy class at existing triangle centroids. These are counts, not area, '
                      'species or shrub heights. No canopy input was applied to the material trial.'}


def audit():
    vertices, faces = read_mesh(COARSE)
    triangles = vertices[faces]
    xy = triangles[:, :, :2]
    intersects = ((xy.max(axis=1) >= LOW) & (xy.min(axis=1) <= HIGH)).all(axis=1)
    chosen = ((xy.min(axis=1) >= LOW) & (xy.max(axis=1) <= HIGH)).all(axis=1)
    if not chosen.any() or not np.array_equal(intersects, chosen):
        raise RuntimeError('Island selection box crossed terrain triangles')
    selected = faces[chosen]
    nodes, ids = np.unique(selected, return_inverse=True)
    ids = ids.reshape(-1, 3)
    if np.intersect1d(nodes, faces[~chosen]).size:
        raise RuntimeError('Island shares vertices with terrain that would retain the original material')
    face_counts = component_face_counts(ids, len(nodes))
    project = Transformer.from_crs(4326, 6634, always_xy=True)
    origin = json.loads((ROOT / 'config/aoi.json').read_text(encoding='utf-8'))['origin_lon_lat']
    origin_xy = np.asarray(project.transform(*origin))
    landmark = np.asarray(project.transform(*MARKER_WGS84)) - origin_xy
    centroids = triangles[chosen].mean(axis=1)
    target = np.vstack((centroids[:, :2], landmark))
    heights, sources = tile_values(target + origin_xy)
    supported = np.isfinite(heights[:-1])
    if not np.isfinite(heights[-1]) or supported.mean() < .95 or not np.all((landmark > LOW) & (landmark < HIGH)):
        raise RuntimeError('Insufficient independent NOAA support for the island selection')
    elevations = centroids[supported, 2] - heights[:-1][supported]
    return {
        'coarse_source': str(COARSE.relative_to(ROOT)), 'source_assets': sources,
        'reference_wgs84': MARKER_WGS84, 'reference_grid_EN_m': landmark.tolist(),
        'reference_source_NAVD88_m': float(heights[-1]), 'origin_grid_EPSG_6634_m': origin_xy.tolist(),
        'reference_bearing_from_spawn_deg': math.degrees(math.atan2(*(landmark - CAMERA))),
        'selection_EN_m': [LOW.tolist(), HIGH.tolist()],
        'full_mesh_faces': len(faces), 'island_faces': len(selected), 'component_faces': face_counts,
        'crossing_faces': int((intersects & ~chosen).sum()), 'shared_vertex_count': 0,
        'island_xyz_min_m': vertices[nodes].min(axis=0).tolist(),
        'island_xyz_max_m': vertices[nodes].max(axis=0).tolist(), 'centroids_in_valid_source': int(supported.sum()),
        'centroid_height_error_m': {'median': float(np.median(elevations)),
                                    'p95_absolute': float(np.percentile(np.abs(elevations), 95)),
                                    'max_absolute': float(np.abs(elevations).max())},
        'canopy': canopy_coverage(centroids[:, :2] + origin_xy),
        'limits': 'NOAA NAVD88 land heights and existing 0.825 m visual water plane are provisional together; '
                  'this component audit does not infer a shoreline, land-cover map or missing terrain.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = audit()
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
