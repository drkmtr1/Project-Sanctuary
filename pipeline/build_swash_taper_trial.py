"""Build a shoreline cutout and optical sheet that narrow at both ends."""
from collections import Counter
import importlib.util
import json
from math import floor, isclose
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


PATH = Path(__file__).with_name('build_swash_strip_trial.py')
_spec = importlib.util.spec_from_file_location('swash_strip_geometry', PATH)
strip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(strip)
OUTPUT = strip.OUTPUT.with_name('swash_taper_trial')
TAPER_M = 3.0


def smoothstep(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def knotted_taper(x):
    """Use the same piecewise linear taper as the cutout edges."""
    end_distance = min(x - strip.X_MIN, strip.X_MAX - x)
    if not 0 < end_distance < TAPER_M:
        return float(end_distance >= TAPER_M)
    a = floor(end_distance / strip.STEP) * strip.STEP
    b = a + strip.STEP
    alpha = (end_distance - a) / strip.STEP
    return (1 - alpha) * smoothstep(a / TAPER_M) + alpha * smoothstep(b / TAPER_M)


def outline():
    xs = strip.guarded_axis(strip.X_MIN, strip.X_MIN + TAPER_M)
    xs += strip.guarded_axis(strip.X_MAX - TAPER_M, strip.X_MAX)
    inside = xs[1:-1]
    land = [strip.position(x, strip.LANDWARD * knotted_taper(x)) for x in inside]
    sea = [strip.position(x, strip.SEAWARD * knotted_taper(x)) for x in reversed(inside)]
    return [strip.position(strip.X_MIN, 0), *land, strip.position(strip.X_MAX, 0), *sea]


def polygon_area(points):
    return abs(sum(x * ny - y * nx for (x, y), (nx, ny) in zip(points, points[1:] + points[:1]))) / 2


def cutout(vertices, faces, uv_faces):
    polygon = outline()
    x0, x1, y0, y1 = strip.CELL
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    cell_ids = {i for i, (x, y, _) in enumerate(vertices) if (x, y) in corners}
    local = [i for i, face in enumerate(faces) if set(face) <= cell_ids]
    if len(cell_ids) != 4 or len(local) != 2 or any(not isclose(vertices[i][2], strip.WATER_Z, abs_tol=1e-6) for i in cell_ids):
        raise RuntimeError('The taper must lie inside the known flat ocean cell')
    diagonal = next(edge for edge, count in strip.edge_counts([faces[i] for i in local]).items() if count == 2)
    diagonal_edge = tuple(corners.index(vertices[i][:2]) for i in diagonal)
    constraints = [(0, 1), (1, 2), (2, 3), (3, 0), diagonal_edge]
    constraints += [(4 + i, 4 + (i + 1) % len(polygon)) for i in range(len(polygon))]
    points, _, triangles, _, _, _ = delaunay_2d_cdt([Vector(p) for p in corners + polygon], constraints, [], 0, 1e-6)
    points = [tuple(p) for p in points]
    indices = {vertices[i][:2]: i for i in cell_ids}
    for point in points:
        if point not in indices:
            indices[point] = len(vertices)
            vertices.append((*point, vertices[diagonal[0]][2]))

    kept = [(face, uv) for i, (face, uv) in enumerate(zip(faces, uv_faces)) if i not in local]
    final = kept.copy()
    removed_area = 0.0
    for face in triangles:
        xy = [points[i] for i in face]
        if len(xy) != 3 or polygon_area(xy) < 1e-7:
            raise RuntimeError('Degenerate triangle in constrained tessellation')
        x, y = (sum(p[i] for p in xy) / 3 for i in (0, 1))
        distance, taper = strip.cross_shore(x, y), knotted_taper(x)
        if taper > 0 and strip.LANDWARD * taper < distance < strip.SEAWARD * taper:
            removed_area += polygon_area(xy)
            continue
        a, b, c = xy
        if (b[0] - a[0]) * (c[1] - a[1]) < (b[1] - a[1]) * (c[0] - a[0]):
            xy.reverse()
        for source in local:
            source_xy = [vertices[i][:2] for i in faces[source]]
            weights = [strip.barycentric(point, source_xy) for point in xy]
            if all(w is not None and min(w) >= -2e-6 for w in weights):
                coordinates = tuple(tuple(sum(w * uv[axis] for w, uv in zip(row, uv_faces[source])) for axis in (0, 1)) for row in weights)
                final.append((tuple(indices[point] for point in xy), coordinates))
                break
        else:
            raise RuntimeError('Tessellation crossed the prior ocean-cell diagonal')

    final_faces, final_uvs = zip(*final)
    counts = strip.edge_counts(final_faces)
    prior_boundary = {edge for edge, count in strip.edge_counts(faces).items() if count == 1}
    boundary = {edge for edge, count in counts.items() if count == 1}
    opening = boundary - prior_boundary
    if any(count > 2 for count in counts.values()) or not prior_boundary <= boundary or len(opening) < len(polygon):
        raise RuntimeError('Unexpected exterior geometry or disconnected cutout edges')
    for i, degree in Counter(i for edge in opening for i in edge).items():
        x, y, _ = vertices[i]
        d, t = strip.cross_shore(x, y), knotted_taper(x)
        if degree != 2 or min(abs(d - strip.LANDWARD * t), abs(d - strip.SEAWARD * t)) > 2e-5:
            raise RuntimeError('The only added boundary must be the planned tapered opening')
    if not isclose(removed_area, polygon_area(polygon), abs_tol=1e-3):
        raise RuntimeError('Cutout area did not match the design')
    return final_faces, final_uvs, {'unchanged_source_faces': len(kept), 'opening_boundary_edges': len(opening), 'opening_area_m2': removed_area}


def make_sheet():
    x_min = strip.X_MIN - strip.OVERLAP
    x_max = strip.X_MAX + strip.OVERLAP
    xs = strip.guarded_axis(x_min, x_max)
    # The center keeps the original 25 cm rows. The same row count contracts
    # with the tapered opening, retaining a 75 cm overlap around the cutout.
    rows = 1 + round((strip.SEAWARD - strip.LANDWARD + 2 * strip.OVERLAP) / strip.STEP)
    vertices, waves, blend = [], [], []
    for row in range(rows):
        fraction = row / (rows - 1)
        for x in xs:
            taper = knotted_taper(x)
            land, sea = strip.LANDWARD * taper, strip.SEAWARD * taper
            distance = (1 - fraction) * (land - strip.OVERLAP) + fraction * (sea + strip.OVERLAP)
            _, y = strip.position(x, distance)
            vertices.append((x, y, strip.WATER_Z + strip.SHEET_LIFT))
            waves.append(((x + 10000) / 20000, (-y + 10000) / 20000))
            inside = min(x - strip.X_MIN, strip.X_MAX - x, distance - land, sea - distance)
            envelope = smoothstep(1 + inside / strip.OVERLAP)
            end_closure = 1 - taper
            offshore_closure = max(0, min(1, 1 - (sea - distance) / 1.5))
            # The UE FBX importer flips V. The end closure is tied to the
            # same taper as the geometry and is full at both tips.
            blend.append((envelope, 1 - max(end_closure, offshore_closure)))
    faces = []
    for row in range(rows - 1):
        for column in range(len(xs) - 1):
            a = row * len(xs) + column
            b, c = a + 1, a + len(xs)
            faces.extend(((a, b, c), (b, c + 1, c)))
    if any(polygon_area([vertices[i][:2] for i in face]) <= 0 for face in faces):
        raise RuntimeError('Collapsed sheet triangle')
    return vertices, faces, [[waves[i] for i in face] for face in faces], [[blend[i] for i in face] for face in faces]


def main():
    if not bpy.app.background or bpy.data.filepath or OUTPUT.exists():
        raise RuntimeError('Use a fresh Blender background process and an unused taper output directory')
    # Tapering only narrows the original supported footprint. Check the whole
    # rectangular-strip envelope as a conservative superset of the trial.
    support = strip.verify_terrain_support()
    vertices, source_faces, source_uvs = strip.load_source()
    faces, uvs, topology = cutout(vertices, source_faces, source_uvs)
    sheet = make_sheet()
    OUTPUT.mkdir()
    strip.OUTPUT = OUTPUT
    strip.export('swash_taper_ocean_cutout', vertices, faces, uvs)
    strip.export('swash_taper_optical_sheet', *sheet)
    report = {
        'source_ocean': strip.INPUT.relative_to(strip.ROOT).as_posix(),
        'taper_length_x_m': TAPER_M, 'cutout_faces': len(faces), 'sheet_faces': len(sheet[1]),
        'height_cm': 100 * (.76 + strip.WATER_Z), 'sheet_lift_cm': 100 * strip.SHEET_LIFT,
        'overlap_m_in_parameter_space': strip.OVERLAP, 'conservative_terrain_probes': support, 'topology': topology,
        'limitations': 'Local visual trial. Discrete terrain support, no surveyed shoreline, water depth, motion, or likeness claim.',
    }
    (OUTPUT / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
