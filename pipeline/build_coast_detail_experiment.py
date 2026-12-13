"""Build and audit a local NOAA 1 m terrain trial for the sawtooth coast.

The input 5 m mesh stays intact. The emitted coarse copy retains its vertex
table and all faces outside a sample-center cutout. A source-supported
connector joins the remaining coarse faces to the inset fine terrain.
"""

import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from math import cos, radians, sin
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.merge import merge
from rasterio.windows import Window, from_bounds, transform as window_transform
from shapely.geometry import Polygon, box, mapping
from shapely.ops import unary_union


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/raw/noaa_10335/subset-manifest.json'
COARSE = ROOT / 'data/derived/noaa_10335_preview/beach_5m.obj'
OUTPUT = ROOT / 'data/derived/noaa_10335_coast_detail_experiment'
WINDOW = (632450, 2366330, 632800, 2366700)
OUTER = (632452.5, 2366332.5, 632797.5, 2366697.5)
INSET = 5
PIXELS = ((580, 350), (610, 350), (640, 350), (670, 350), (700, 350), (720, 345), (750, 350))


def edge(a, b):
    return tuple(sorted((a, b)))


def edges(triangles):
    counts = Counter()
    for a, b, c in triangles:
        counts.update((edge(a, b), edge(b, c), edge(a, c)))
    return counts


def ray_hit(triangles, pixel):
    # Reproduce the fixed 1600x900 Unreal camera from east-seam-main-with.png.
    # OBJ metres use north-positive, opposite to Unreal Y.
    xyz = np.asarray(triangles, dtype=float) / 1000
    origin = np.array((397.0, -173.44, 5.6))
    pitch = radians(-8)
    px, py = pixel
    right = px / 800 - 1
    up = (1 - py / 450) * 0.5625
    direction = np.array((cos(pitch) - up * sin(pitch), -right, sin(pitch) + up * cos(pitch)))
    first = xyz[:, 0]
    side1, side2 = xyz[:, 1] - first, xyz[:, 2] - first
    cross = np.cross(direction, side2)
    det = np.einsum('ij,ij->i', side1, cross)
    inverse = np.divide(1.0, det, out=np.zeros_like(det), where=np.abs(det) > 1e-10)
    delta = origin - first
    u = np.einsum('ij,ij->i', delta, cross) * inverse
    q = np.cross(delta, side1)
    v = (q @ direction) * inverse
    distance = np.einsum('ij,ij->i', side2, q) * inverse
    hits = distance[(distance > 0) & (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1 + 1e-8)]
    if hits.size == 0:
        return None
    location = origin + hits.min() * direction
    return [round(float(coordinate), 3) for coordinate in location]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument('--beach-focused', action='store_true',
                          help='Keep the original 5 m terrain south of EPSG:6634 northing 2366412.5')
    variants.add_argument('--beach-compact', action='store_true',
                          help='Keep the original 5 m terrain south of EPSG:6634 northing 2366442.5')
    args = parser.parse_args()
    window, outer_bounds, output = WINDOW, OUTER, OUTPUT
    if args.beach_focused:
        window = (632450, 2366410, 632800, 2366700)
        outer_bounds = (632452.5, 2366412.5, 632797.5, 2366697.5)
        output = OUTPUT.with_name(OUTPUT.name + '_beach')
    elif args.beach_compact:
        window = (632450, 2366440, 632800, 2366700)
        outer_bounds = (632452.5, 2366442.5, 632797.5, 2366697.5)
        output = OUTPUT.with_name(OUTPUT.name + '_compact')

    source = json.loads(SOURCE.read_text())
    origin_x, origin_y = json.loads(COARSE.with_name('preview.json').read_text())['origin_projected_epsg_6634_m']
    west, south, east, north = outer_bounds
    inner_w, inner_s, inner_e, inner_n = (west + INSET, south + INSET, east - INSET, north - INSET)
    ring = box(*outer_bounds).difference(box(inner_w, inner_s, inner_e, inner_n))

    def local(x, y, z):
        return round((x - origin_x) * 1000), round((y - origin_y) * 1000), round(z * 1000)

    def local_xy(x, y):
        return local(x, y, 0)[:2]

    with ExitStack() as stack:
        inputs = [stack.enter_context(rasterio.open(ROOT / item['path'])) for item in source['tiles']]
        data, transform = merge(inputs, bounds=window, res=1, nodata=-9999, masked=True)
    fine = data[0]
    valid = ~np.ma.getmaskarray(fine) & np.isfinite(fine.data)

    def face_source_valid(polygon):
        win = from_bounds(*polygon.bounds, transform=transform).round_offsets().round_lengths()
        win = Window(max(0, int(win.col_off) - 1), max(0, int(win.row_off) - 1),
                     int(win.width) + 3, int(win.height) + 3).intersection(
                         Window(0, 0, fine.shape[1], fine.shape[0]))
        row, col = int(win.row_off), int(win.col_off)
        height, width = int(win.height), int(win.width)
        touched = geometry_mask([mapping(polygon)], out_shape=(height, width),
                                transform=window_transform(win, transform), invert=True, all_touched=True)
        covered = valid[row:row + height, col:col + width]
        return bool(touched.any() and covered[touched].all())

    points = [None]
    coarse_nodes = {}
    coarse_kept, coarse_removed = [], []
    coarse_vertex_lines, coarse_face_lines = [], []
    lx0, ly0 = local_xy(west, south)
    lx1, ly1 = local_xy(east, north)
    with COARSE.open(encoding='ascii') as stream:
        for line in stream:
            if line.startswith('v '):
                xyz = tuple(round(float(i) * 1000) for i in line.split()[1:])
                if (xyz[0] - lx0) % 5000 or (xyz[1] - ly0) % 5000:
                    raise RuntimeError('Cutout bounds must align with the existing 5 m sample grid')
                points.append(xyz)
                coarse_nodes[xyz[:2]] = xyz
                coarse_vertex_lines.append(line)
            elif line.startswith('f '):
                face = tuple(points[int(i)] for i in line.split()[1:])
                inside = sum(lx0 <= x <= lx1 and ly0 <= y <= ly1 for x, y, z in face)
                if inside == 3:
                    coarse_removed.append(face)
                else:
                    # A grid-aligned rectangle cannot cross the interior of a coarse face.
                    # Boundary-only contact is retained byte for byte.
                    if any(lx0 < x < lx1 and ly0 < y < ly1 for x, y, z in face):
                        raise RuntimeError('Cutout crosses an existing coarse face')
                    coarse_kept.append(face)
                    coarse_face_lines.append(line)

    fine_nodes = {}
    for row, col in zip(*np.nonzero(valid)):
        x, y = transform * (int(col) + 0.5, int(row) + 0.5)
        if inner_w <= x <= inner_e and inner_s <= y <= inner_n:
            fine_nodes[x, y] = local(x, y, float(fine.data[row, col]))
    retained_edges = edges(coarse_kept)
    coarse_boundary = {key for key, n in retained_edges.items() if n == 1}
    fine_faces = []
    for x, y in fine_nodes:
        if all(k in fine_nodes for k in ((x + 1, y), (x, y - 1), (x + 1, y - 1))):
            a, b, c, d = (fine_nodes[k] for k in ((x, y), (x + 1, y), (x, y - 1), (x + 1, y - 1)))
            fine_faces.extend(((a, c, b), (b, c, d)))
    fine_edges = edges(fine_faces)
    fine_boundary = {key for key, n in fine_edges.items() if n == 1}

    def samples(first, last, step):
        return [first + i * step for i in range(round((last - first) / step) + 1)]

    sides = {
        'west': ([(west, y) for y in samples(south, north, 5)],
                 [(inner_w, y) for y in samples(inner_s, inner_n, 1)], 1),
        'east': ([(east, y) for y in samples(south, north, 5)],
                 [(inner_e, y) for y in samples(inner_s, inner_n, 1)], 1),
        'south': ([(x, south) for x in samples(west, east, 5)],
                  [(x, inner_s) for x in samples(inner_w, inner_e, 1)], 0),
        'north': ([(x, north) for x in samples(west, east, 5)],
                  [(x, inner_n) for x in samples(inner_w, inner_e, 1)], 0),
    }

    def supported(nodes, boundary):
        return [a is not None and b is not None and edge(a, b) in boundary for a, b in zip(nodes, nodes[1:])]

    def near(flags, index):
        return (index > 0 and flags[index - 1]) or (index < len(flags) and flags[index])

    connector, polygons, side_stats = [], [], {}
    for side, (outside, inside, axis) in sides.items():
        outer = [coarse_nodes.get(local_xy(x, y)) for x, y in outside]
        inner = [fine_nodes.get(xy) for xy in inside]
        outside_flags = supported(outer, coarse_boundary)
        inside_flags = supported(inner, fine_boundary)
        outer_index = inner_index = rejected = accepted = 0
        while outer_index < len(outer) - 1 or inner_index < len(inner) - 1:
            i, j = outer_index, inner_index
            if j == len(inner) - 1 or (i < len(outer) - 1 and outside[i + 1][axis] <= inside[j + 1][axis]):
                xy = [outside[i], outside[i + 1], inside[j]]
                face = (outer[i], outer[i + 1], inner[j])
                attached = outside_flags[i] and near(inside_flags, j)
                outer_index += 1
            else:
                xy = [outside[i], inside[j + 1], inside[j]]
                face = (outer[i], inner[j + 1], inner[j])
                attached = inside_flags[j] and near(outside_flags, i)
                inner_index += 1
            if not attached or None in face:
                rejected += 1
                continue
            a, b, c = xy
            twice_area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            polygon = Polygon(xy)
            if twice_area == 0 or not face_source_valid(polygon):
                rejected += 1
                continue
            if not ring.covers(polygon):
                raise RuntimeError('Connector face overlaps either of the terrain meshes')
            connector.append(face if twice_area > 0 else (face[0], face[2], face[1]))
            polygons.append(polygon)
            accepted += 1
        side_stats[side] = {'coarse_support': sum(outside_flags), 'fine_support': sum(inside_flags),
                            'connector_triangles': accepted, 'skipped_triangles': rejected}

    if not coarse_removed or not fine_faces or not connector:
        raise RuntimeError('The trial requires nonempty input, fine patch, and connector')
    if abs(sum(p.area for p in polygons) - unary_union(polygons).area) > 1e-6:
        raise RuntimeError('Coincident connector face interiors')
    stitch_edges = edges(connector)
    stitch_boundary = {key for key, n in stitch_edges.items() if n == 1}
    coarse_attached = stitch_boundary & coarse_boundary
    fine_attached = stitch_boundary & fine_boundary
    if not coarse_attached or not fine_attached:
        raise RuntimeError('The connector does not attach to both terrain meshes')
    combined = retained_edges + fine_edges + stitch_edges
    bad_edges = sum(n > 2 for n in combined.values())
    if bad_edges:
        raise RuntimeError(f'Combined terrain has {bad_edges} nonmanifold edges')
    xyz = np.asarray(connector, dtype=float)
    normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    slopes = np.degrees(np.arctan2(np.linalg.norm(normals[:, :2], axis=1), normals[:, 2]))
    open_edges = sorted(stitch_boundary - coarse_attached - fine_attached)

    def write_obj(path, description, faces):
        vertices = sorted({point for face in faces for point in face})
        indices = {point: index for index, point in enumerate(vertices, 1)}
        with path.open('w', encoding='ascii', newline='\n') as stream:
            stream.write(f'# {description}; X east Y north Z up metres, NOAA 10335 NAVD88 GEOID12B\n')
            for x, y, z in vertices:
                stream.write(f'v {x / 1000:.3f} {y / 1000:.3f} {z / 1000:.3f}\n')
            for a, b, c in faces:
                stream.write(f'f {indices[a]} {indices[b]} {indices[c]}\n')

    rays = []
    patched = fine_faces + connector
    for pixel in PIXELS:
        rays.append({'pixel': pixel, 'before_xyz_m': ray_hit(coarse_removed, pixel),
                     'after_xyz_m': ray_hit(patched, pixel)})
    if any(r['before_xyz_m'] is not None for r in rays[1:4]) or any(r['after_xyz_m'] is None for r in rays[1:4]):
        raise RuntimeError('The patch did not close the three observed camera ray misses')

    output.mkdir(parents=True, exist_ok=True)
    with (output / 'coast_5m_cutout.obj').open('w', encoding='ascii', newline='\n') as stream:
        stream.write('# Isolated NOAA 10335 5 m coast detail cutout; existing vertex table and outside faces retained\n')
        stream.writelines(coarse_vertex_lines)
        stream.writelines(coarse_face_lines)
    write_obj(output / 'coast_1m_inset.obj', 'Isolated 1 m coast detail', fine_faces)
    write_obj(output / 'coast_1m_5m_connector.obj', 'Isolated coast detail connector', connector)
    report = {
        'coarse_input_sha256': sha256(COARSE.read_bytes()).hexdigest(),
        'noaa_subset_manifest_sha256': sha256(SOURCE.read_bytes()).hexdigest(),
        'datum': 'NOAA 10335 NAVD88 GEOID12B',
        'source_window_epsg6634_m': window,
        'outer_cutout_epsg6634_m': outer_bounds,
        'fine_inset_epsg6634_m': (inner_w, inner_s, inner_e, inner_n),
        'source_1m_valid_samples': int(valid.sum()),
        'source_1m_samples': valid.size,
        'coarse_faces_kept': len(coarse_kept), 'coarse_faces_removed': len(coarse_removed),
        'fine_triangles': len(fine_faces), 'connector_triangles': len(connector),
        'exact_coarse_attachment_edges': len(coarse_attached),
        'exact_fine_attachment_edges': len(fine_attached),
        'open_connector_boundary_edges': len(open_edges),
        'open_connector_edges_local_xyz_mm': open_edges,
        'combined_nonmanifold_edges': bad_edges,
        'connector_triangle_slope_degrees': {'median': round(float(np.median(slopes)), 2),
                                             'p95': round(float(np.quantile(slopes, .95)), 2),
                                             'max': round(float(slopes.max()), 2)},
        'side_support': side_stats,
        'fixed_capture_rays_local_east_north_up_m': rays,
        'limitations': 'Ray intersections use the in-window OBJ faces only. Source no-data remains open. Rendering, collision and walking require independent Unreal validation.',
    }
    (output / 'coast_detail_audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
