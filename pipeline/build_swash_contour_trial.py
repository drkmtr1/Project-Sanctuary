"""Export a bounded thin nearshore strip along the existing terrain intersection."""
from bisect import bisect_right
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
TERRAIN = ROOT / 'data/derived/noaa_10335_shore/shore_1m.obj'
OUTPUT = ROOT / 'data/derived/water_transition_experiment/swash_contour_trial'
CELL = (120.0, 20.0, 200.0, 80.0)
X_MIN, X_MAX = 123.0, 166.5
WATER_Z = .825
STEP, TAPER, OVERLAP = .25, 8.0, .75
LAND, SEA = -2.0, 3.0


def source_faces():
    """Read the existing NOAA wave-window mesh faces and clip by XY bounds."""
    vertices = []
    x0, y0, x1, y1 = CELL
    with TERRAIN.open(encoding='utf-8') as source:
        for line in source:
            if line.startswith('v '):
                vertices.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith('f '):
                ids = [int(value.split('/', 1)[0]) for value in line.split()[1:]]
                if len(ids) != 3 or min(ids) < 1:
                    raise RuntimeError('Unexpected source terrain face')
                points = [vertices[i - 1] for i in ids]
                x, y, _ = zip(*points)
                if min(x) <= x1 and max(x) >= x0 and min(y) <= y1 and max(y) >= y0:
                    yield points


def interpolate(knots, x):
    if not knots[0][0] - 1e-6 <= x <= knots[-1][0] + 1e-6:
        raise RuntimeError('Attempted to use a contour outside its supported reach')
    i = max(0, min(len(knots) - 2, bisect_right(knots, x, key=lambda p: p[0]) - 1))
    ax, ay = knots[i]
    bx, by = knots[i + 1]
    return ay + (by - ay) * (x - ax) / (bx - ax)


def read_contour():
    """Use the workspace GIS Python for a full polygon coverage proof."""
    from shapely import STRtree, union_all
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import linemerge

    cell = box(*CELL)
    faces, triangles, crossings = [], [], []
    for points in source_faces():
        polygon = Polygon([p[:2] for p in points])
        if polygon.area < 1e-8:
            continue
        faces.append(points)
        triangles.append(polygon)
        hits = []
        for a, b in zip(points, points[1:] + points[:1]):
            if (a[2] >= WATER_Z) != (b[2] >= WATER_Z):
                mix = (WATER_Z - a[2]) / (b[2] - a[2])
                hits.append(tuple(round(a[i] + (b[i] - a[i]) * mix, 9) for i in (0, 1)))
        if len(hits) == 2 and hits[0] != hits[1]:
            crossings.append(LineString(hits))
    shoreline = linemerge(union_all(crossings)).intersection(cell)
    parts = getattr(shoreline, 'geoms', (shoreline,))
    branch = max((part for part in parts if part.geom_type == 'LineString'), key=lambda part: part.length)
    start, end = X_MIN - OVERLAP, X_MAX + OVERLAP
    margin = 2 * STEP
    xs = [start - margin + i * STEP for i in range(round((end - start + 2 * margin) / STEP) + 1)]
    dense = []
    for x in xs:
        crossing = branch.intersection(LineString([(x, CELL[1]), (x, CELL[3])]))
        if crossing.geom_type != 'Point' or crossing.is_empty:
            raise RuntimeError(f'Expected one raw terrain/water crossing at X={x:.2f} m')
        dense.append((x, crossing.y))
    weights = (1, 2, 3, 2, 1)
    smoothed = [(dense[i][0], sum(weights[j] * dense[i + j - 2][1] for j in range(5)) / 9) for i in range(2, len(dense) - 2)]
    max_shift = max(abs(y - dense[i + 2][1]) for i, (_, y) in enumerate(smoothed))
    if max_shift > .20:
        raise RuntimeError(f'Smoothing moved the source contour by {max_shift:.3f} m')

    extent = Polygon([(x, y + LAND - OVERLAP) for x, y in smoothed]
                     + [(x, y + SEA + OVERLAP) for x, y in reversed(smoothed)])
    coverage = union_all(triangles)
    if not extent.is_valid or not cell.covers(extent) or cell.boundary.distance(extent) < .25:
        raise RuntimeError('Smoothed footprint leaves the guarded flat water cell')
    if not coverage.covers(extent):
        raise RuntimeError(f'Smoothed footprint exposes {extent.difference(coverage).area:.6f} m² of unsupported terrain')
    if not extent.covers(branch.intersection(box(start, CELL[1], end, CELL[3]))):
        raise RuntimeError('Smoothed footprint no longer contains the source crossing')

    index = STRtree(triangles)

    def height(x, y):
        results = []
        for i in index.query(Point(x, y), predicate='intersects'):
            a, b, c = faces[i]
            ux, uy, uz = (b[k] - a[k] for k in range(3))
            vx, vy, vz = (c[k] - a[k] for k in range(3))
            dx, dy = x - a[0], y - a[1]
            det = ux * vy - uy * vx
            if abs(det) > 1e-10:
                u, v = (dx * vy - dy * vx) / det, (ux * dy - uy * dx) / det
                results.append(a[2] + u * uz + v * vz)
        if not results:
            raise RuntimeError(f'No source terrain at X={x:.2f}, north={y:.2f} m')
        return max(results)

    for x, y in smoothed:
        if height(x, y + LAND - OVERLAP) <= WATER_Z or height(x, y + SEA + OVERLAP) >= WATER_Z:
            raise RuntimeError(f'The footprint needs dry-land and submerged support at X={x:.2f} m')

    views = []
    for label, tip, inward in (('west-tip', X_MIN, 1), ('east-tip', X_MAX, -1)):
        x = tip + 1.5 * inward
        north = interpolate(smoothed, x) - 3.2
        z = height(x, north) + 1.7
        target_x = tip + .25 * inward
        target_north = interpolate(smoothed, target_x) + .7
        dx, dy = target_x - x, north - target_north
        yaw = math.degrees(math.atan2(dy, dx))
        pitch = math.degrees(math.atan2(WATER_Z - z, math.hypot(dx, dy)))
        views.append((label, [round(v * 100, 2) for v in (x, -north, z)], yaw, pitch, 75))

    trimmed = branch.intersection(box(X_MIN, CELL[1], X_MAX, CELL[3]))
    return {
        'source': TERRAIN.relative_to(ROOT).as_posix(), 'flat_cell_xy_m': CELL,
        'raw_contour_length_in_cell_m': branch.length, 'trial_raw_contour_length_m': trimmed.length,
        'x_range_m': [X_MIN, X_MAX], 'taper_length_along_x_m': TAPER, 'smoothed_knots': smoothed,
        'max_smoothing_shift_m': max_shift, 'covered_envelope_m2': extent.area,
        'min_flat_cell_boundary_clearance_m': cell.boundary.distance(extent),
        'source_face_count_for_coverage': len(triangles), 'cross_shore_endpoint_checks': len(smoothed) * 2,
        'actual_tip_cameras': views,
    }


def build():
    import bpy

    if not bpy.app.background or bpy.data.filepath or OUTPUT.exists():
        raise RuntimeError('Use a fresh Blender background process and unused contour trial output path')
    gis = ROOT / '.venv/Scripts/python.exe'
    if not gis.is_file():
        raise RuntimeError('Expected the existing local GIS Python environment')
    result = subprocess.run([str(gis), str(Path(__file__).resolve()), '--measure'], check=True, capture_output=True, text=True)
    report = json.loads(result.stdout)

    spec = importlib.util.spec_from_file_location('swash_taper_geometry', Path(__file__).with_name('build_swash_taper_trial.py'))
    taper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(taper)
    strip = taper.strip
    strip.X_MIN, strip.X_MAX = X_MIN, X_MAX
    knots = report['smoothed_knots']
    strip.position = lambda x, d: (x, interpolate(knots, x) + d)
    # The tessellator also classifies triangles far outside the opening.
    # A zero taper excludes them, so only the nearby crossing is relevant.
    strip.cross_shore = lambda x, y: y - interpolate(knots, max(knots[0][0], min(knots[-1][0], x)))
    strip.OUTPUT = OUTPUT
    taper.TAPER_M = TAPER

    def outline():
        xs = strip.guarded_axis(X_MIN, X_MAX)
        near = [strip.position(x, LAND * taper.knotted_taper(x)) for x in xs[1:-1]]
        far = [strip.position(x, SEA * taper.knotted_taper(x)) for x in reversed(xs[1:-1])]
        return [strip.position(xs[0], 0), *near, strip.position(xs[-1], 0), *far]

    taper.outline = outline
    vertices, original, source_uv = strip.load_source()
    faces, uvs, topology = taper.cutout(vertices, original, source_uv)
    sheet = taper.make_sheet()
    OUTPUT.mkdir()
    strip.export('swash_contour_ocean_cutout', vertices, faces, uvs)
    strip.export('swash_contour_optical_sheet', *sheet)
    report.update({
        'topology': topology, 'cutout_faces': len(faces), 'sheet_faces': len(sheet[1]),
        'water_height_cm': 100 * WATER_Z, 'sheet_lift_cm': 100 * strip.SHEET_LIFT,
        'limits': 'Static local rendering trial over existing terrain. This is not measured shoreline, depth, or tide.',
    })
    (OUTPUT / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'smoothed_knots'}, indent=2))


if __name__ == '__main__':
    if '--measure' in sys.argv:
        print(json.dumps(read_contour()))
    else:
        build()
