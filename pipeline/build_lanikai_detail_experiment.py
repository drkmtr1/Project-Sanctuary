"""Build a bounded 1 m NOAA test patch near a public Lanikai photo viewpoint.

This is isolated from the playable map. Existing cells are retained unchanged;
missing cells stay open and overlapping coarse terrain is not removed here.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--stitch-inset', action='store_true', help='Generate the inset patch for a separate seam experiment')
args = parser.parse_args()
manifest = json.loads((ROOT / 'data/raw/noaa_10335/aoi-manifest.json').read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e0, n0 = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
photos = json.loads((ROOT / 'reports/local/reference-viewpoints.json').read_text())['photos']
photo = next(p for p in photos if p['name'] == 'The Moks from Lanikai')
e, n = Transformer.from_crs(4326, 6634, always_xy=True).transform(photo['lon'], photo['lat'])
# Start at the existing 5 m / 10 m tile boundary; keep the experiment in the
# 10 m region. Bounds are projected, not traced from imagery.
bounds = (633020, 2365980, 633390, 2366470) if args.stitch_inset else (633000, round(n - 250), 633400, round(n + 250))
if not (bounds[0] < e < bounds[2] and bounds[1] < n < bounds[3]):
    raise RuntimeError('Reference point is outside the expected test bounds')
datasets = []
for item in manifest['tiles']:
    ds = rasterio.open(ROOT / item['path'])
    b = ds.bounds
    if b.right >= bounds[0] and b.left <= bounds[2] and b.top >= bounds[1] and b.bottom <= bounds[3]:
        datasets.append(ds)
    else:
        ds.close()
try:
    array, transform = merge(datasets, bounds=bounds, res=1, nodata=-9999,
                             masked=True, resampling=Resampling.nearest)
finally:
    for dataset in datasets:
        dataset.close()
height = array[0].data
valid = ~np.ma.getmaskarray(array[0]) & np.isfinite(height)
indices = np.zeros(height.shape, dtype=np.int32)
indices[valid] = np.arange(1, int(valid.sum()) + 1)
quad = valid[:-1, :-1] & valid[:-1, 1:] & valid[1:, :-1] & valid[1:, 1:]
out = ROOT / 'data/derived/noaa_10335_lanikai_experiment'
out.mkdir(parents=True, exist_ok=True)
stem = 'lanikai_1m_inset' if args.stitch_inset else 'lanikai_1m'
with (out / (stem + '.obj')).open('w', encoding='ascii', newline='\n') as f:
    f.write('# NOAA 10335 1 m Lanikai test; X east Y north Z up metres, NAVD88 GEOID12B\n')
    for row, col in zip(*np.nonzero(valid)):
        x, y = transform * (int(col) + .5, int(row) + .5)
        f.write(f'v {x-e0:.3f} {y-n0:.3f} {height[row, col]:.3f}\n')
    for row, col in zip(*np.nonzero(quad)):
        a, b = indices[row, col], indices[row, col + 1]
        c, d = indices[row + 1, col], indices[row + 1, col + 1]
        f.write(f'f {a} {c} {b}\nf {b} {c} {d}\n')
meta = {'bounds_epsg6634_m': bounds, 'resolution_m': 1, 'shape': list(height.shape),
        'valid_vertices': int(valid.sum()), 'triangles': int(quad.sum()) * 2,
        'vertical_datum': 'NAVD88 GEOID12B',
        'limits': 'Isolated test; missing cells are open. Coarse terrain overlap and seams require a separate solution.'}
(out / (stem + '.json')).write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
print(json.dumps(meta, indent=2))
