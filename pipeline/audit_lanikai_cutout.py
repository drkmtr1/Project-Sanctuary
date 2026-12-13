"""Audit a grid-aligned Lanikai cutout before constructing any new meshes.

This reports valid coarse edge faces and 1 m coverage. It does not fill holes,
construct a seam or change the playable map.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.merge import merge

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'data/raw/noaa_10335/aoi-manifest.json').read_text())
datasets = [rasterio.open(ROOT / item['path']) for item in manifest['tiles']]
try:
    coarse, tc = merge(datasets, res=10, nodata=-9999, masked=True, resampling=Resampling.nearest)
    fine, tf = merge(datasets, bounds=(633000, 2365965, 633410, 2366485), res=1,
                     nodata=-9999, masked=True, resampling=Resampling.nearest)
finally:
    for dataset in datasets:
        dataset.close()
cm = ~np.ma.getmaskarray(coarse[0])
fm = ~np.ma.getmaskarray(fine[0])
left, bottom, right, top = 633015, 2365975, 633395, 2366475
def coarse_index(x, y):
    col = round((x - tc.c) / tc.a - .5)
    row = round((y - tc.f) / tc.e - .5)
    actual_x, actual_y = tc * (col + .5, row + .5)
    if abs(actual_x-x) > 1e-6 or abs(actual_y-y) > 1e-6:
        raise ValueError('Ring is not aligned to coarse sample centers')
    return row, col
top_row, left_col = coarse_index(left, top)
bottom_row, right_col = coarse_index(right, bottom)
edges = {}
for name, span in {
    'west': (cm[top_row:bottom_row, left_col-1:left_col+1] & cm[top_row+1:bottom_row+1, left_col-1:left_col+1]).all(axis=1),
    'east': (cm[top_row:bottom_row, right_col:right_col+2] & cm[top_row+1:bottom_row+1, right_col:right_col+2]).all(axis=1),
    'north': (cm[top_row-1:top_row+1, left_col:right_col] & cm[top_row-1:top_row+1, left_col+1:right_col+1]).all(axis=0),
    'south': (cm[bottom_row:bottom_row+2, left_col:right_col] & cm[bottom_row:bottom_row+2, left_col+1:right_col+1]).all(axis=0),
}.items():
    edges[name] = {'valid_outside_quads': int(span.sum()), 'total_spans': int(span.size),
                   'supported_span_indices': np.flatnonzero(span).tolist()}
report = {'outer_ring_sample_centers_epsg6634_m': [left, bottom, right, top],
          'fine_source_valid_cells': int(fm.sum()), 'fine_source_total_cells': int(fm.size),
          'outer_coarse_edge_spans': edges,
          'limitations': 'Preconstruction audit only. Coarse support alone does not authorize a connector: fine neighboring quads and underlying source cells must also be valid. No-data spans and corners remain unresolved.'}
out = ROOT / 'reports/local/lanikai-cutout-audit.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in report.items() if k != 'outer_coarse_edge_spans'}, indent=2))
for name, info in edges.items():
    print(name, info['valid_outside_quads'], '/', info['total_spans'])
