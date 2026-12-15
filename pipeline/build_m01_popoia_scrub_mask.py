"""Build a soft attribution mask on the existing C-CAP-supported Popoiʻa faces."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

from audit_m01_popoia import CANOPY, COARSE, ROOT, read_mesh


REPORT = ROOT / 'reports/local/m01-popoia-scrub'
SOURCE = ROOT / 'reports/local/m01-popoia-rock/source-audit-with-canopy.json'
REFERENCE = ROOT / 'reports/local/m01-popoia-rock/geometry-receipt.json'
WEST, NORTH, EXTENT, SIZE = 570., 396., 176., 256
SCRUB = 2
ZERO_BAND_M = .8
FULL_WEIGHT_M = 4.0
NEIGHBORHOOD_PIXELS = 7


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def sample_canopy(dataset, source_xy, origin):
    projected = source_xy + origin
    east, north = Transformer.from_crs(6634, dataset.crs, always_xy=True).transform(
        projected[..., 0], projected[..., 1])
    col, row = ~dataset.transform * (east, north)
    width, height = dataset.width, dataset.height
    if not ((col >= 0.) & (col < width) & (row >= 0.) & (row < height)).all():
        raise RuntimeError('Source layout or grid leaves the measured canopy window')
    data = dataset.read(1, masked=True)[row.astype(int), col.astype(int)]
    if np.ma.getmaskarray(data).any() or not np.isin(data, [0, 1, 2]).all():
        raise RuntimeError('Unknown or unsupported C-CAP sample in the trial window')
    return data.data


def build(source):
    if sha256(CANOPY) != source['canopy']['sha256']:
        raise RuntimeError('Use the exact source-classification cache from the geographic audit')
    vertices, faces = read_mesh(COARSE)
    triangles = vertices[faces]
    xy = triangles[:, :, :2]
    low, high = source['selection_EN_m']
    inside = ((xy.min(axis=1) >= low) & (xy.max(axis=1) <= high)).all(axis=1)
    if len(faces) != source['full_mesh_faces'] or inside.sum() != source['island_faces']:
        raise RuntimeError('The source terrain component differs from the audited mesh')
    island = triangles[inside]
    origin = np.asarray(source['origin_grid_EPSG_6634_m'])
    station = (np.arange(SIZE) + .5) * (EXTENT / SIZE)
    points = np.stack(np.meshgrid(WEST + station, NORTH - station), axis=-1)
    with rasterio.open(CANOPY) as dataset:
        if (dataset.crs.to_epsg(), dataset.res) != (32604, (1., 1.)):
            raise RuntimeError('Unexpected NOAA 2021 source georeferencing')
        face_classes = sample_canopy(dataset, island.mean(axis=1)[:, :2], origin)
        pixels = sample_canopy(dataset, points, origin)
    eligible = island[face_classes == SCRUB]
    if len(eligible) != source['canopy']['nearest_centroid_counts']['scrub_or_shrub']:
        raise RuntimeError('Eligible faces do not match the independently audited scrub count')
    footprint = shapely.union_all(shapely.polygons(eligible[:, :, :2]))
    grid = shapely.points(points)
    interior = shapely.covers(footprint, grid)
    distances = shapely.distance(footprint.boundary, grid)
    inset = np.clip((distances - ZERO_BAND_M)/(FULL_WEIGHT_M - ZERO_BAND_M), 0., 1.)
    feather = inset * inset * (3. - 2. * inset)
    pad = NEIGHBORHOOD_PIXELS // 2
    density = np.lib.stride_tricks.sliding_window_view(
        np.pad(pixels == SCRUB, pad), (NEIGHBORHOOD_PIXELS, NEIGHBORHOOD_PIXELS)).mean(axis=(-2,-1))
    weight = np.where(interior, feather * density, 0.)
    mask = np.rint(255. * weight).astype(np.uint8)
    if (mask[~interior].any() or mask[distances <= ZERO_BAND_M].any()
            or mask.max() != 255 or not (mask[interior] > 0).any() or mask[[0, -1], :].any()
            or mask[:, [0, -1]].any()):
        raise RuntimeError('The mask has insufficient coverage or leaks past its supported footprint')
    unreal_units = np.rint(eligible * [10000., -10000., 10000.]).astype(np.int64)
    signatures = [sorted(tuple(vertex) for vertex in face.tolist()) for face in unreal_units]
    if len(set(tuple(signature) for signature in signatures)) != len(eligible):
        raise RuntimeError('An audited scrub face signature is duplicated')
    return mask, {
        'source_mask_sha256': source['canopy']['sha256'],
        'source_component_sha256': sha256(COARSE),
        'previous_native_geometry': json.loads(REFERENCE.read_text(encoding='utf-8')),
        'island_faces': source['island_faces'], 'scrub_faces': len(eligible),
        'scrub_face_signatures_ue_cm_0_01': signatures,
        'component_selection_EN_m': source['selection_EN_m'],
        'mask_bounds_EN_m': [WEST, NORTH - EXTENT, WEST + EXTENT, NORTH],
        'texture_resolution': [SIZE, SIZE], 'texture_grid_m': EXTENT / SIZE,
        'source_grid_m': 1., 'source_class': SCRUB,
        'centroid_method': 'Nearest 2021 C-CAP cell at each existing 5 m terrain triangle centroid',
        'feather_zero_band_m': ZERO_BAND_M, 'feather_full_weight_from_edge_m': FULL_WEIGHT_M,
        'scrub_density_window_m': NEIGHBORHOOD_PIXELS * (EXTENT / SIZE),
        'pixels_with_nonzero_weight': int(np.count_nonzero(mask)),
        'pixels_outside_selected_component_with_nonzero_weight': int(np.count_nonzero(mask[~interior])),
        'pixels_inside_zero_band_with_nonzero_weight': int(np.count_nonzero(mask[distances <= ZERO_BAND_M])),
        'footprint_m2': float(footprint.area),
        'limits': '0.6875 m mask pixels are oversampling for shading, not a finer vegetation survey. '
                  'This class does not establish plant locations, species, height or current vegetation.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=REPORT / 'mask')
    args = parser.parse_args()
    source = json.loads(SOURCE.read_text(encoding='utf-8'))
    mask, metadata = build(source)
    args.output.mkdir(parents=True)
    image = args.output / 'popoia_scrub_feather.png'
    with rasterio.open(image, 'w', driver='PNG', width=SIZE, height=SIZE, count=1, dtype='uint8') as out:
        out.write(mask, 1)
    metadata['mask_sha256'] = sha256(image)
    (args.output / 'mask-receipt.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
