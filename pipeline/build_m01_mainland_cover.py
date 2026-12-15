"""Build a bounded material-only canopy correction for the observed mainland shoulder."""

import argparse
import hashlib
import json
import re

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

from audit_m01_popoia import CANOPY, ROOT, TILES


REPORT = ROOT / 'reports/local/m01-mainland-cover'
GUIDE = REPORT / 'guide-filtered'
SOURCE_SHA = 'fdfe0fe7ce70cfdf8b9300879d715051ddd4825519a70b42cea3dd07967dc3cc'
BOUNDS = (128, -512, 768, 32)
PIXEL = 1.
MIN_RENDER_HEIGHT = 2.55
FULL_RENDER_HEIGHT = 4.25
DRY_SOURCE_HEIGHT = 1.45
MAX_BLEND = .88
FEATHER = 24


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x * x * (3. - 2. * x)


def erode(image, radius):
    padded = np.pad(image, radius, constant_values=False)
    offsets = range(2 * radius + 1)
    rows = np.logical_and.reduce([padded[i:i + image.shape[0], :] for i in offsets])
    return np.logical_and.reduce([rows[:, i:i + image.shape[1]] for i in offsets])


def mean(image, radius):
    padded = np.pad(image.astype(np.float64), radius)
    integral = np.pad(padded.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    size = 2 * radius + 1
    return (integral[size:, size:] - integral[size:, :-size]
            - integral[:-size, size:] + integral[:-size, :-size]) / size ** 2


def dem_image(transform, shape):
    target = np.full(shape, np.nan, dtype=np.float32)
    left, top = transform * (0, 0)
    right, bottom = transform * (shape[1], shape[0])
    hashes = {}
    for path in sorted(TILES.glob('*.tif')):
        with rasterio.open(path) as source:
            a, b, c, d = source.bounds
            if a >= right or b >= top or c <= left or d <= bottom:
                continue
            parts = [component.to_epsg() for component in CRS.from_wkt(source.crs.to_wkt()).sub_crs_list]
            if parts != [6634, 5703] or source.res != (.5, .5):
                raise RuntimeError(f'Expected NOAA 10335 source with NAVD88 height: {path}')
            plane = np.full(shape, np.nan, dtype=np.float32)
            reproject(rasterio.band(source, 1), plane, dst_transform=transform,
                      src_crs='EPSG:6634', dst_crs='EPSG:6634', dst_nodata=np.nan,
                      resampling=Resampling.nearest)
            available = np.isfinite(plane)
            if (available & np.isfinite(target)).any():
                raise RuntimeError(f'Duplicate source elevation cells: {path}')
            target[available] = plane[available]
            hashes[path.name] = digest(path)
    if not hashes:
        raise RuntimeError('No NOAA 10335 inputs intersect the observed shoulder')
    return target, hashes


def make_mask():
    if digest(CANOPY) != SOURCE_SHA:
        raise RuntimeError('Expected the reviewed 2021 NOAA canopy tile window')
    bounds = BOUNDS
    wgs = json.loads((ROOT / 'config/aoi.json').read_text(encoding='utf-8'))['origin_lon_lat']
    e, n = Transformer.from_crs(4326, 6634, always_xy=True).transform(*wgs)
    transform = from_origin(e + bounds[0], n + bounds[3], PIXEL, PIXEL)
    shape = bounds[3] - bounds[1], bounds[2] - bounds[0]
    cover = np.full(shape, 255, dtype=np.uint8)
    with rasterio.open(CANOPY) as ds:
        if ds.crs.to_epsg() != 32604 or ds.res != (1., 1.):
            raise RuntimeError('Unexpected canopy reference frame')
        reproject(rasterio.band(ds, 1), cover, dst_transform=transform,
                  dst_crs='EPSG:6634', dst_nodata=255, resampling=Resampling.nearest)
    if not set(np.unique(cover)).issubset({0, 1, 2, 255}):
        raise RuntimeError('Unreviewed canopy classes in the render guide')
    height, tiles = dem_image(transform, shape)
    canopy = (cover == 1) | (cover == 2)
    dry = np.isfinite(height) & (height >= DRY_SOURCE_HEIGHT)
    safety = erode(dry & (cover != 255), 7)
    margin = np.minimum(np.minimum(np.arange(shape[0]), np.arange(shape[0])[::-1])[:, None],
                        np.minimum(np.arange(shape[1]), np.arange(shape[1])[::-1])[None, :])
    # Soft local density edges. The 3 × 3 guard leaves a one-cell sampling margin.
    support = canopy & safety & (height >= MIN_RENDER_HEIGHT) & (height < 19.)
    density = mean(support, 4)
    enclosed = erode(safety, 1)
    weight = MAX_BLEND * smooth((density - .20) / .62) * smooth(mean(safety, 8))
    weight *= smooth(margin / FEATHER) * enclosed
    red = np.rint(weight * 255).astype(np.uint8)
    pixels = int(np.count_nonzero(red))
    if not 1000 < pixels < 100000 or (red[~enclosed] != 0).any():
        raise RuntimeError(f'Correction is missing, too broad, or outside its surrounded dry support ({pixels} cells)')
    if red.max() > round(MAX_BLEND * 255) or not np.all(red[margin == 0] == 0):
        raise RuntimeError('Correction exceeds its authored weight or has a non-zero clamping edge')
    return red, cover, height, support, tiles, (e, n)


def summarize_projections(red, cover, height):
    scenes, low_count = {}, 0
    for path in sorted(REPORT.glob('*-rays.json')):
        rows = []
        document = json.loads(path.read_text(encoding='utf-8'))
        for ray in document['rays']:
            if ray['hit'] is None:
                continue
            east, north, z = ray['hit']['xyz']
            y, x = int(np.floor(BOUNDS[3] - north)), int(np.floor(east - BOUNDS[0]))
            if not (0 <= x < red.shape[1] and 0 <= y < red.shape[0]):
                continue
            old_blend = np.clip((z - 5.) / 15., 0., 1.)
            shade = red[y, x].item() / 255. * smooth((z - MIN_RENDER_HEIGHT)
                                                       / (FULL_RENDER_HEIGHT - MIN_RENDER_HEIGHT))
            if (cover[y, x] in (1, 2) and old_blend <= .55 and shade > .50
                    and ray['hit']['label'] in ('SM_Beach_5m_Cutout', 'SM_Coast_1m_Provisional', 'SM_Shore_1m_Provisional')):
                low_count += 1
            rows.append({'uv': ray['uv'], **ray['hit'], 'canopy_class': int(cover[y, x]),
                         'source_height_m': float(height[y, x]) if np.isfinite(height[y, x]) else None,
                         'height_only_blend': float(old_blend), 'correction_blend': float(shade)})
        scenes[path.stem] = rows
    if set(scenes) != {'central-rays', 'spawn-rays', 'owner-rays', 'west-bank-rays'} or low_count < 3:
        raise RuntimeError('Need at least three traced weakly shaded main-beach points with direct canopy support')
    return {'matched_weak_height_blend_points': low_count, 'scenes': scenes}


def build():
    red, cover, height, support, tiles, origin = make_mask()
    projection = summarize_projections(red, cover, height)
    GUIDE.mkdir()
    image = GUIDE / 'mainland_canopy.png'
    # Power-of-two texture for filtered mips, with the unobserved region padded with zero.
    padded = np.pad(red, ((0, 1024 - red.shape[0]), (0, 1024 - red.shape[1])))
    with rasterio.open(image, 'w', driver='PNG', width=padded.shape[1], height=padded.shape[0],
                       count=1, dtype='uint8') as dst:
        dst.write(padded, indexes=1)
    counts = {str(value): int(((cover == value) & (red > 0)).sum()) for value in (0, 1, 2, 255)}
    data = {'bounds_EN_m': BOUNDS, 'origin_EPSG_6634_m': origin, 'canopy_source_sha256': SOURCE_SHA,
            'elevation_source_tiles': tiles, 'mask_sha256': digest(image), 'cell_size_m': PIXEL,
            'texture_sample_span_m': [padded.shape[1] * PIXEL, padded.shape[0] * PIXEL],
            'maximum_blend': MAX_BLEND, 'minimum_cover_height_UE_m': MIN_RENDER_HEIGHT,
            'full_cover_height_UE_m': FULL_RENDER_HEIGHT, 'minimum_dry_NEIGHBORHOOD_NAVD88_m': DRY_SOURCE_HEIGHT,
            'sampled_valid_dry_square_radius_m': 8, 'zero_outer_edge_verified': True,
            'source_supported_core_pixels': int(support.sum()), 'nonzero_pixels_by_canopy_class': counts,
            'nonzero_pixels_outside_valid_supported_dry_neighborhood': 0,
            'note': '2021 canopy footprints guide artistic surfacing. Class-zero margins are feathered from '
                    'nearby canopy in supported inland DEM cells. No species, exact plants, ground cover below '
                    'the canopy or surveyed relation to the approximate ocean level is implied.',
            **projection}
    with (GUIDE / 'audit.json').open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2)
    print(json.dumps({k: v for k, v in data.items() if k not in ('elevation_source_tiles', 'scenes')}, indent=2))


def measure(run):
    folder = REPORT / run
    proof = json.loads((folder / 'complete.json').read_text(encoding='utf-8'))
    audit = json.loads((GUIDE / 'audit.json').read_text(encoding='utf-8'))
    measurements = {}
    for scene, evidence in proof['scenes'].items():
        site_results = {}
        runs = evidence['runs']
        for site, pair in audit['scenes'].items():
            name = site.removesuffix('-rays')
            rgb = []
            for variant in ('baseline', 'cover'):
                capture = runs[variant][0]['fixed'][name]
                with rasterio.open(folder / capture['frame']['image']) as src:
                    rgb.append(src.read([1, 2, 3]).astype(float))
            h, w = rgb[0].shape[1:]
            points = {'shoulder': [], 'low_terrain_control': [], 'water_control': [(.18, .57)]}
            for row in pair:
                if (row['label'] in ('SM_Beach_5m_Cutout', 'SM_Coast_1m_Provisional', 'SM_Shore_1m_Provisional')
                        and row['canopy_class'] in (1, 2) and row['correction_blend'] > .50
                        and row['height_only_blend'] <= .55):
                    points['shoulder'].append(row['uv'])
                if row['xyz'][2] <= MIN_RENDER_HEIGHT - .15 and row['uv'][1] > .32:
                    points['low_terrain_control'].append(row['uv'])
            measured = {}
            for region, coords in points.items():
                windows = []
                for u, v in coords:
                    x, y = int(u * w), int(v * h)
                    windows.append(np.stack([image[:, y-2:y+3, x-2:x+3] for image in rgb]))
                if windows:
                    a, b = np.concatenate(windows, axis=2)
                    luma = np.asarray([.2126, .7152, .0722])
                    measured[region] = {'points': len(coords),
                                        'green_minus_red_before': float(np.median(a[1] - a[0])),
                                        'green_minus_red_after': float(np.median(b[1] - b[0])),
                                        'median_abs_channel_delta': float(np.median(np.abs(b - a))),
                                        'median_luma_delta': float(np.median(luma @ (b - a).reshape(3, -1)))}
            site_results[name] = measured
        measurements[scene] = site_results
    with (folder / 'render-measures.json').open('x', encoding='utf-8') as stream:
        json.dump(measurements, stream, indent=2)


def read_luma(path):
    with rasterio.open(path) as image:
        r, g, b = image.read([1, 2, 3]).astype(float)
    return .2126 * r + .7152 * g + .0722 * b


def measure_detail(run, softer):
    folder = REPORT / run
    red, cover, _, _, _, _ = make_mask()
    rays = json.loads((folder / 'closer-rays.json').read_text(encoding='utf-8'))['rays']
    result = {'total_projected_rays': len(rays), 'scenes': {}}
    for scene in ('day', 'morning'):
        baseline = read_luma(folder / f'{scene}-baseline.png')
        normal = read_luma(folder / f'{scene}-cover.png')
        soft_base = read_luma(REPORT / softer / f'{scene}-baseline.png')
        soft = read_luma(REPORT / softer / f'{scene}-cover.png')
        height, width = baseline.shape
        classes = {'bright_largely_unchanged': [], 'darkened_after_trial': []}
        for row in rays:
            hit = row['hit']
            if not hit or hit['label'] not in ('SM_Beach_5m_Cutout', 'SM_Coast_1m_Provisional', 'SM_Shore_1m_Provisional'):
                continue
            east, north, z = hit['xyz']
            x_source = int(np.floor(east - BOUNDS[0]))
            y_source = int(np.floor(BOUNDS[3] - north))
            if not (4.3 <= z <= 17. and 0 <= x_source < red.shape[1] and 0 <= y_source < red.shape[0]):
                continue
            u, v = row['uv']
            x, y = int(u * width), int(v * height)
            window = np.s_[y-1:y+2, x-1:x+2]
            luma_before = float(baseline[window].mean())
            delta = float((normal[window] - baseline[window]).mean())
            category = 'darkened_after_trial' if delta < -18. else 'bright_largely_unchanged'
            if category == 'bright_largely_unchanged' and (delta <= -5. or luma_before <= 140.):
                continue
            classes[category].append(dict(uv=[u, v], xyz=hit['xyz'], canopy=int(cover[y_source, x_source]),
                                          guide=float(red[y_source, x_source] / 255.), delta=delta,
                                          softer_delta=float((soft[window] - soft_base[window]).mean())))
        measurements = {}
        for category, samples in classes.items():
            if samples:
                measurements[category] = {'samples': len(samples),
                                          'classes': {str(value): sum(row['canopy'] == value for row in samples)
                                                      for value in (0, 1, 2, 255)},
                                          'guide_median': float(np.median([row['guide'] for row in samples])),
                                          'normal_delta_median': float(np.median([row['delta'] for row in samples])),
                                          'softer_delta_median': float(np.median([row['softer_delta'] for row in samples])),
                                          'points': samples}
        result['scenes'][scene] = measurements
    with (folder / 'closer-measures.json').open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--measure', help='Measure a completed fixed-camera native run by name.')
    mode.add_argument('--measure-detail', nargs=2, metavar=('MAIN_RUN', 'SOFTER_RUN'),
                      help='Attribute the lighter and darker bands in the closer controls.')
    args = parser.parse_args()
    names = [args.measure] if args.measure else (args.measure_detail or [])
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', name) for name in names):
        parser.error('Use existing simple report labels')
    if args.measure:
        measure(args.measure)
    elif args.measure_detail:
        measure_detail(*args.measure_detail)
    else:
        build()


if __name__ == '__main__':
    main()
