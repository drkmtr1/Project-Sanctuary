"""Create a provisional, hole-preserving OBJ from the initial NOAA tile subset."""
import json
import argparse
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--full-aoi', action='store_true')
parser.add_argument('--shore-detail', action='store_true')
parser.add_argument('--shore-native-experiment', action='store_true', help='Write an isolated native 0.5 m shore mesh for visual comparison')
parser.add_argument('--lanikai-cutout-experiment', action='store_true', help='Cut only the isolated 10 m Lanikai test region')
args = parser.parse_args()
if args.shore_native_experiment and not args.shore_detail:
    raise ValueError('Native shore experiment requires --shore-detail')
if args.full_aoi and args.shore_detail:
    raise ValueError('Choose one resolution')
if args.lanikai_cutout_experiment and not args.full_aoi:
    raise ValueError('The Lanikai cutout requires --full-aoi')
manifest_file = 'aoi-manifest.json' if args.full_aoi else 'subset-manifest.json'
resolution = 10 if args.full_aoi else .5 if args.shore_native_experiment else 1 if args.shore_detail else 5
manifest = json.loads((ROOT / 'data/raw/noaa_10335' / manifest_file).read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e0, n0 = Transformer.from_crs('EPSG:4326', 'EPSG:6634', always_xy=True).transform(*origin)
detail_bounds = (round(e0 - 100), round(n0 - 250), round(e0 + 400), round(n0 + 250))
paths = [ROOT / tile['path'] for tile in manifest['tiles']]
datasets = [rasterio.open(path) for path in paths]
try:
    arr, transform = merge(datasets, bounds=detail_bounds if args.shore_detail else None,
                           res=resolution, nodata=-9999.0, masked=True, resampling=Resampling.nearest)
finally:
    for ds in datasets:
        ds.close()
height = arr[0].data
valid = ~np.ma.getmaskarray(arr[0]) & np.isfinite(height)
if args.full_aoi:
    # Leave a seam around the detailed beach preview instead of stacking two surfaces.
    subset = json.loads((ROOT / 'data/raw/noaa_10335/subset-manifest.json').read_text())
    with rasterio.open(ROOT / subset['tiles'][0]['path']) as first:
        west, south, east, north = first.bounds
    for tile in subset['tiles'][1:]:
        with rasterio.open(ROOT / tile['path']) as source:
            west, south = min(west, source.bounds.left), min(south, source.bounds.bottom)
            east, north = max(east, source.bounds.right), max(north, source.bounds.top)
    rows, cols = np.indices(height.shape)
    xs = transform.c + (cols + 0.5) * transform.a
    ys = transform.f + (rows + 0.5) * transform.e
    valid &= ~((xs >= west) & (xs <= east) & (ys >= south) & (ys <= north))
elif not args.shore_detail:
    rows, cols = np.indices(height.shape)
    xs = transform.c + (cols + 0.5) * transform.a
    ys = transform.f + (rows + 0.5) * transform.e
    valid &= ~((xs >= detail_bounds[0]) & (xs <= detail_bounds[2]) &
               (ys >= detail_bounds[1]) & (ys <= detail_bounds[3]))
if not valid.any() or float(height[valid].max()) <= float(height[valid].min()):
    raise ValueError('DEM merge is empty or has no elevation variation')
indices = np.zeros(height.shape, dtype=np.int32)
indices[valid] = np.arange(1, int(valid.sum()) + 1)
out = ROOT / ('data/derived/noaa_10335_shore_native_experiment' if args.shore_native_experiment else 'data/derived/noaa_10335_lanikai_cutout_experiment' if args.lanikai_cutout_experiment else 'data/derived/noaa_10335_aoi' if args.full_aoi else 'data/derived/noaa_10335_shore' if args.shore_detail else 'data/derived/noaa_10335_preview')
out.mkdir(parents=True, exist_ok=True)
obj = out / ('shore_0_5m.obj' if args.shore_native_experiment else 'aoi_10m.obj' if args.full_aoi else 'shore_1m.obj' if args.shore_detail else 'beach_5m.obj')
if args.shore_native_experiment and obj.exists():
    raise RuntimeError('Refusing to overwrite native shore experiment')
faces = 0
with obj.open('w', encoding='ascii', newline='\n') as f:
    f.write(f'# NOAA 10335 provisional {resolution}m mesh; X east, Y north, Z NAVD88 metres\n')
    for row, col in zip(*np.nonzero(valid)):
        x, y = transform * (int(col) + 0.5, int(row) + 0.5)
        f.write(f'v {x-e0:.3f} {y-n0:.3f} {height[row,col]:.3f}\n')
    for row in range(height.shape[0] - 1):
        for col in range(height.shape[1] - 1):
            a,b,c,d = indices[row,col],indices[row,col+1],indices[row+1,col],indices[row+1,col+1]
            if a and b and c and d:
                if args.lanikai_cutout_experiment:
                    x0, y0 = transform * (col + .5, row + .5)
                    x1, y1 = transform * (col + 1.5, row + 1.5)
                    if x0 >= 633015 and x1 <= 633395 and y0 <= 2366475 and y1 >= 2365975:
                        continue
                f.write(f'f {a} {c} {b}\nf {b} {c} {d}\n')
                faces += 2
meta = {'source_manifest': f'data/raw/noaa_10335/{manifest_file}', 'resolution_m': resolution,
        'origin_projected_epsg_6634_m': [e0,n0], 'vertical_datum': 'NAVD88 GEOID12B',
        'grid_shape': list(height.shape), 'valid_vertices': int(valid.sum()), 'triangles': faces,
        'min_m': float(height[valid].min()), 'max_m': float(height[valid].max()),
        'axis': 'OBJ X east, Y north, Z up; metres', 'nodata': 'omitted; no faces bridge missing cells',
        'limitations': 'provisional subset; no ocean bathymetry; WGS84 to PA11 transform accuracy not independently validated',
        'excluded_detail_bounds_epsg6634': [west,south,east,north] if args.full_aoi else None}
meta['shore_detail_bounds_epsg6634'] = detail_bounds
if args.lanikai_cutout_experiment:
    meta['lanikai_experimental_cutout_sample_centers_epsg6634'] = [633015, 2365975, 633395, 2366475]
    meta['limitations'] += '; experimental Lanikai cutout is open and must be stitched before use'
(out / 'preview.json').write_text(json.dumps(meta, indent=2)+'\n', encoding='utf-8')
print(json.dumps(meta, indent=2))
