"""Bridge valid samples at the south edge of the 1 m NOAA patch.

The strip joins existing 1 m and 5 m surface edges; missing data is never filled.
Coordinates and elevations retain the source's projected frame and datum.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'data/raw/noaa_10335/subset-manifest.json').read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e0, n0 = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
bounds = (round(e0 - 100), round(n0 - 250), round(e0 + 400), round(n0 + 250))
datasets = [rasterio.open(ROOT / item['path']) for item in manifest['tiles']]
try:
    fine, tf = merge(datasets, bounds=bounds, res=1, nodata=-9999, masked=True, resampling=Resampling.nearest)
    coarse, tc = merge(datasets, res=5, nodata=-9999, masked=True, resampling=Resampling.nearest)
finally:
    for dataset in datasets:
        dataset.close()
fine, coarse = fine[0], coarse[0]
fr = fine.shape[0] - 1
cr = int(np.ceil((bounds[1] - tc.f) / tc.e - 0.5))
if cr < 0 or cr + 1 >= coarse.shape[0]:
    raise ValueError('No coarse surface south of the patch')
_, fy = tf * (0.5, fr + 0.5)
_, cy = tc * (0.5, cr + 0.5)
if not cy < bounds[1] <= fy:
    raise ValueError('Unexpected south edge alignment')
fm, cm = np.ma.getmaskarray(fine), np.ma.getmaskarray(coarse)
vertices, faces = [], []
segments = skipped = 0
for cc in range(coarse.shape[1] - 1):
    left, _ = tc * (cc + 0.5, cr + 0.5)
    right, _ = tc * (cc + 1.5, cr + 0.5)
    fc0 = round((left - tf.c) / tf.a - 0.5)
    fc1 = round((right - tf.c) / tf.a - 0.5)
    if fc0 < 0 or fc1 >= fine.shape[1] or fc1 - fc0 != 5:
        continue
    if cm[cr:cr + 2, cc:cc + 2].any() or fm[fr - 1:fr + 1, fc0:fc1 + 1].any():
        skipped += 1
        continue
    points = [(left, cy, float(coarse[cr, cc])), (right, cy, float(coarse[cr, cc + 1]))]
    for fc in range(fc0, fc1 + 1):
        x, y = tf * (fc + 0.5, fr + 0.5)
        points.append((x, y, float(fine[fr, fc])))
    start = len(vertices) + 1
    vertices.extend(points)
    # Fan faces wind upwards in the projected X-east, Y-north frame.
    for j in range(2, len(points) - 1):
        faces.append((start, start + j + 1, start + j))
    faces.append((start, start + 1, start + len(points) - 1))
    segments += 1
out = ROOT / 'data/derived/noaa_10335_shore'
out.mkdir(parents=True, exist_ok=True)
with (out / 'south_seam.obj').open('w', encoding='ascii', newline='\n') as f:
    f.write('# NOAA 10335 valid-data south seam; metres, NAVD88 GEOID12B\n')
    for x, y, z in vertices:
        f.write(f'v {x-e0:.3f} {y-n0:.3f} {z:.3f}\n')
    for a, b, c in faces:
        f.write(f'f {a} {b} {c}\n')
meta = {'valid_segments': segments, 'skipped_nodata_segments': skipped,
        'triangles': len(faces), 'seam_width_m': round(fy-cy, 3),
        'limits': 'South edge only; no-data segments remain open; requires collision and visual validation.'}
(out / 'south-seam.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
print(json.dumps(meta, indent=2))
