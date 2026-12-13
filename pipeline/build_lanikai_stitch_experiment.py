"""Build conservative 1 m / 10 m Lanikai connector triangles, locally only.

The outer ring follows 10 m sample centers; the inner ring follows inset 1 m
centers. A monotone zipper partitions each side and its two corner diagonals.
Triangles touching source no-data or unsupported neighboring faces are omitted.
This script never changes the playable map.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.merge import merge
from rasterio.windows import Window, from_bounds, transform as window_transform
from pyproj import Transformer
from shapely.geometry import Polygon, mapping
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'data/raw/noaa_10335/aoi-manifest.json').read_text())
subset = json.loads((ROOT / 'data/raw/noaa_10335/subset-manifest.json').read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e0, n0 = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
datasets = [rasterio.open(ROOT / item['path']) for item in manifest['tiles']]
try:
    coarse, tc = merge(datasets, res=10, nodata=-9999, masked=True, resampling=Resampling.nearest)
    fine, tf = merge(datasets, bounds=(633005, 2365965, 633405, 2366485), res=1,
                     nodata=-9999, masked=True, resampling=Resampling.nearest)
finally:
    for ds in datasets:
        ds.close()
coarse, fine = coarse[0], fine[0]
cm = ~np.ma.getmaskarray(coarse)
fm = ~np.ma.getmaskarray(fine)
# Match the playable 10 m mesh's existing 5 m subset exclusion exactly.
subset_bounds = []
for item in subset['tiles']:
    with rasterio.open(ROOT / item['path']) as ds:
        subset_bounds.append(ds.bounds)
west = min(b.left for b in subset_bounds); east = max(b.right for b in subset_bounds)
south = min(b.bottom for b in subset_bounds); north = max(b.top for b in subset_bounds)
rows, cols = np.indices(cm.shape)
xs = tc.c + (cols + .5) * tc.a
ys = tc.f + (rows + .5) * tc.e
cm &= ~((xs >= west) & (xs <= east) & (ys >= south) & (ys <= north))

def at(array, mask, transform, x, y):
    col = round((x - transform.c) / transform.a - .5)
    row = round((y - transform.f) / transform.e - .5)
    if not (0 <= row < array.shape[0] and 0 <= col < array.shape[1]):
        return None, None, None
    xx, yy = transform * (col + .5, row + .5)
    if abs(xx-x) > 1e-6 or abs(yy-y) > 1e-6:
        raise ValueError('Non-aligned sample')
    return row, col, float(array.data[row, col]) if mask[row, col] else None

def vertex(array, mask, transform, x, y):
    row, col, z = at(array, mask, transform, x, y)
    return {'x': x, 'y': y, 'z': z, 'row': row, 'col': col}

def outer_quad_valid(side, a, b):
    if a['z'] is None or b['z'] is None:
        return False
    r0, r1 = sorted((a['row'], b['row'])); c0, c1 = sorted((a['col'], b['col']))
    if side == 'west': return bool(cm[r0:r1+1, c0-1:c0+1].all())
    if side == 'east': return bool(cm[r0:r1+1, c0:c0+2].all())
    if side == 'north': return bool(cm[r0-1:r0+1, c0:c1+1].all())
    return bool(cm[r0:r0+2, c0:c1+1].all())

def inner_quad_valid(side, a, b):
    if a['z'] is None or b['z'] is None:
        return False
    r0, r1 = sorted((a['row'], b['row'])); c0, c1 = sorted((a['col'], b['col']))
    if side == 'west': return bool(fm[r0:r1+1, c0:c0+2].all())
    if side == 'east': return bool(fm[r0:r1+1, c0-1:c0+1].all())
    if side == 'north': return bool(fm[r0:r0+2, c0:c1+1].all())
    return bool(fm[r0-1:r0+1, c0:c1+1].all())

def has_adjacent_segment(flags, index):
    return (index > 0 and flags[index-1]) or (index < len(flags) and flags[index])

def source_covers(poly):
    win = from_bounds(*poly.bounds, transform=tf).round_offsets().round_lengths()
    # Expand one cell to include all cells touched at polygon edges.
    win = Window(max(0, int(win.col_off)-1), max(0, int(win.row_off)-1),
                 int(win.width)+3, int(win.height)+3).intersection(Window(0, 0, fine.shape[1], fine.shape[0]))
    rs = slice(int(win.row_off), int(win.row_off+win.height))
    cs = slice(int(win.col_off), int(win.col_off+win.width))
    touched = geometry_mask([mapping(poly)], out_shape=(int(win.height), int(win.width)),
                            transform=window_transform(win, tf), invert=True, all_touched=True)
    return bool(touched.any() and fm[rs, cs][touched].all())

left, bottom, right, top = 633015, 2365975, 633395, 2366475
il, ib, ir, it = 633020.5, 2365980.5, 633389.5, 2366469.5
definitions = {
    'west': ([(left, y) for y in range(bottom, top+1, 10)], [(il, y+.5) for y in range(2365980, 2366470)], 1),
    'east': ([(right, y) for y in range(bottom, top+1, 10)], [(ir, y+.5) for y in range(2365980, 2366470)], 1),
    'south': ([(x, bottom) for x in range(left, right+1, 10)], [(x+.5, ib) for x in range(633020, 633390)], 0),
    'north': ([(x, top) for x in range(left, right+1, 10)], [(x+.5, it) for x in range(633020, 633390)], 0),
}
vertices, faces, polygons, side_stats, vertex_ids = [], [], [], {}, {}
for side, (outer_xy, inner_xy, axis) in definitions.items():
    outer = [vertex(coarse, cm, tc, x, y) for x, y in outer_xy]
    inner = [vertex(fine, fm, tf, x, y) for x, y in inner_xy]
    oflags = [outer_quad_valid(side, a, b) for a, b in zip(outer, outer[1:])]
    iflags = [inner_quad_valid(side, a, b) for a, b in zip(inner, inner[1:])]
    i = j = accepted = rejected = 0
    while i < len(outer)-1 or j < len(inner)-1:
        advance_outer = (j == len(inner)-1 or
                         (i < len(outer)-1 and outer_xy[i+1][axis] <= inner_xy[j+1][axis]))
        if advance_outer:
            points = [outer[i], outer[i+1], inner[j]]
            supported = oflags[i] and has_adjacent_segment(iflags, j)
            i += 1
        else:
            points = [outer[i], inner[j+1], inner[j]]
            supported = iflags[j] and has_adjacent_segment(oflags, i)
            j += 1
        if not supported or any(p['z'] is None for p in points):
            rejected += 1
            continue
        xy = [(p['x'], p['y']) for p in points]
        area2 = ((xy[1][0]-xy[0][0])*(xy[2][1]-xy[0][1]) -
                 (xy[1][1]-xy[0][1])*(xy[2][0]-xy[0][0]))
        if abs(area2) < 1e-9:
            rejected += 1
            continue
        if area2 < 0:
            points[1], points[2] = points[2], points[1]
            xy[1], xy[2] = xy[2], xy[1]
        polygon = Polygon(xy)
        if not source_covers(polygon):
            rejected += 1
            continue
        triangle = []
        for p in points:
            key = (p['x'], p['y'], p['z'])
            if key not in vertex_ids:
                vertices.append(key)
                vertex_ids[key] = len(vertices)
            triangle.append(vertex_ids[key])
        faces.append(tuple(triangle))
        polygons.append(polygon)
        accepted += 1
    side_stats[side] = {'accepted_triangles': accepted, 'skipped_triangles': rejected,
                        'valid_outer_spans': sum(oflags), 'valid_inner_spans': sum(iflags)}
if not faces:
    raise RuntimeError('No valid connector triangles')
area_sum = sum(p.area for p in polygons)
union_area = unary_union(polygons).area
if abs(area_sum-union_area) > 1e-5:
    raise RuntimeError(f'Connector triangle interiors overlap: {area_sum} vs {union_area}')
out = ROOT / 'data/derived/noaa_10335_lanikai_experiment'
out.mkdir(parents=True, exist_ok=True)
with (out / 'lanikai_stitch.obj').open('w', encoding='ascii', newline='\n') as f:
    f.write('# Experimental source-valid NOAA 10335 seam; metres, NAVD88 GEOID12B\n')
    for x, y, z in vertices:
        f.write(f'v {x-e0:.3f} {y-n0:.3f} {z:.3f}\n')
    for a, b, c in faces:
        f.write(f'f {a} {b} {c}\n')
report = {'outer_ring_epsg6634_m': [left, bottom, right, top],
          'inner_ring_sample_centers_epsg6634_m': [il, ib, ir, it],
          'sides': side_stats, 'triangles': len(faces),
          'triangle_area_m2': round(area_sum, 3), 'union_area_m2': round(union_area, 3),
          'limitations': 'Experimental only; skipped no-data remains open. Triangle interior overlap checked within the connector; edge incidence, neighboring mesh overlap, collision, visibility and walking still require independent validation.'}
(out / 'lanikai-stitch-audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
