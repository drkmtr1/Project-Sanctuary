"""Export a bounded optical shoreline trial from the current v35 water FBX.

Run with Blender in background. The opening and sheet are visual approximations
in the existing local scene. They do not establish a shoreline or a water datum.
"""
from collections import Counter
import json
from math import isclose
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'data/derived/water_transition_experiment/water_patch_raise_trial.fbx'
OUTPUT = ROOT / 'data/derived/water_transition_experiment/swash_strip_trial'
TERRAIN = (
    ROOT / 'data/derived/noaa_10335_shore/shore_1m.obj',
    ROOT / 'data/derived/noaa_cudem_9428/shore_gap_fallback.obj',
)
# Blender coordinates are east/north in metres. Existing ocean actor Z is 76 cm.
CELL = (120.0, 200.0, 20.0, 80.0)
WATER_Z = .065
X_MIN, X_MAX = 145.0, 162.5
LANDWARD, SEAWARD = -2.0, 3.0
OVERLAP = .75
SHEET_LIFT = .015
STEP = .25


def cross_shore(x, y):
    return y - (175.0 - .90 * x)


def position(x, distance):
    return x, 175.0 - .90 * x + distance


def edge_counts(triangles):
    return Counter(tuple(sorted((a, b))) for i, j, k in triangles for a, b in ((i, j), (j, k), (k, i)))


def barycentric(point, triangle):
    (ax, ay), (bx, by), (cx, cy) = triangle
    ux, uy = bx - ax, by - ay
    vx, vy = cx - ax, cy - ay
    dx, dy = point[0] - ax, point[1] - ay
    det = ux * vy - uy * vx
    if abs(det) < 1e-10:
        return None
    s, t = (dx * vy - dy * vx) / det, (ux * dy - uy * dx) / det
    return 1 - s - t, s, t


def guarded_axis(start, end):
    count = round((end - start) / STEP)
    if not isclose(start + count * STEP, end, abs_tol=1e-8):
        raise RuntimeError('Trial boundary must align with the sample grid')
    return [start + STEP * i for i in range(count + 1)]


def bounded_terrain_triangles():
    """Read only faces whose XY bounds touch the small review region."""
    min_x, max_x = X_MIN - OVERLAP, X_MAX + OVERLAP
    min_y = position(max_x, LANDWARD - OVERLAP)[1]
    max_y = position(min_x, SEAWARD + OVERLAP)[1]
    triangles = []
    for path in TERRAIN:
        vertices = []
        with path.open(encoding='utf-8') as source:
            for line in source:
                if line.startswith('v '):
                    vertices.append(tuple(map(float, line.split()[1:4])))
                if line.startswith('f '):
                    indices = [int(value.split('/', 1)[0]) for value in line.split()[1:]]
                    if len(indices) != 3 or min(indices) < 1:
                        raise RuntimeError('Unexpected terrain OBJ face')
                    points = [vertices[index - 1] for index in indices]
                    x, y, z = zip(*points)
                    if min(x) <= max_x and max(x) >= min_x and min(y) <= max_y and max(y) >= min_y:
                        triangles.append((tuple(zip(x, y)), z))
    if not triangles:
        raise RuntimeError('No source terrain at candidate')
    return triangles


def verify_terrain_support():
    triangles = bounded_terrain_triangles()
    water_world_z = .76 + WATER_Z
    wet, dry = 0, 0
    xs = guarded_axis(X_MIN - OVERLAP, X_MAX + OVERLAP)
    distances = guarded_axis(LANDWARD - OVERLAP, SEAWARD + OVERLAP)
    for x in xs:
        column = []
        for distance in distances:
            point = position(x, distance)
            matches = []
            for xy, z in triangles:
                weights = barycentric(point, xy)
                if weights is not None and min(weights) >= -1e-7:
                    matches.append(sum(w * h for w, h in zip(weights, z)))
            if not matches:
                raise RuntimeError(f'No terrain support at XY {point!r}')
            height = max(matches)
            column.append(height)
            wet += height < water_world_z
            dry += height >= water_world_z
        if column[0] <= water_world_z or column[-1] >= water_world_z:
            raise RuntimeError(f'Candidate no longer crosses the visible waterline at X={x}')
    return {'spacing_m': STEP, 'supported_samples': wet + dry, 'below_water_samples': wet, 'above_or_at_water_samples': dry}


def load_source():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.fbx(filepath=str(INPUT))
    objects = [obj for obj in bpy.context.selected_objects if obj.type == 'MESH']
    if len(objects) != 1:
        raise RuntimeError('Expected one source water mesh')
    obj = objects[0]
    mesh = obj.data
    uv = mesh.uv_layers.active
    # The FBX importer adds a sub-microradian axis transform even when the
    # authored water vertices are axis aligned. The matching export reapplies it.
    if max(abs(obj.matrix_world[r][c] - float(r == c)) for r in range(4) for c in range(4)) > 1e-6:
        raise RuntimeError('Unexpected source object transform')
    vertices = [tuple(vertex.co) for vertex in mesh.vertices]
    faces = [tuple(polygon.vertices) for polygon in mesh.polygons]
    uvs = [tuple(tuple(uv.data[index].uv) for index in p.loop_indices) for p in mesh.polygons]
    if (len(vertices), len(faces)) != (100, 162) or any(len(f) != 3 for f in faces):
        raise RuntimeError('Unexpected v35 source topology')
    if any(count > 2 for count in edge_counts(faces).values()):
        raise RuntimeError('Source mesh has nonmanifold edges')
    if not isclose(max(z for x, y, z in vertices), WATER_Z, abs_tol=1e-5):
        raise RuntimeError('Unexpected v35 water height')
    return vertices, faces, uvs


def cut_opening(vertices, faces, uvs):
    x0, x1, y0, y1 = CELL
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    polygon = [position(X_MIN, LANDWARD), position(X_MAX, LANDWARD), position(X_MAX, SEAWARD), position(X_MIN, SEAWARD)]
    cell_ids = {i for i, (x, y, z) in enumerate(vertices) if (x, y) in corners}
    local_indices = [i for i, face in enumerate(faces) if set(face) <= cell_ids]
    if len(cell_ids) != 4 or len(local_indices) != 2 or any(not isclose(vertices[i][2], WATER_Z, abs_tol=1e-6) for i in cell_ids):
        raise RuntimeError('Cutout must fit in one known flat v35 cell')
    local_faces = [faces[i] for i in local_indices]
    diagonal = next(edge for edge, count in edge_counts(local_faces).items() if count == 2)
    outer_edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
    opening_edges = [(4, 5), (5, 6), (6, 7), (7, 4)]
    diagonal_edge = tuple(corners.index(vertices[i][:2]) for i in diagonal)
    points, _, triangles, _, _, _ = delaunay_2d_cdt(
        [Vector(point) for point in corners + polygon],
        outer_edges + opening_edges + [diagonal_edge], [], 0, 1e-6,
    )
    if any(len(face) != 3 for face in triangles):
        raise RuntimeError('Expected triangles from the constrained tessellator')
    local_vertices = [tuple(point) for point in points]
    index_lookup = [next((i for i in cell_ids if vertices[i][:2] == point), -1) for point in local_vertices]
    for index, point in enumerate(local_vertices):
        if index_lookup[index] < 0:
            index_lookup[index] = len(vertices)
            vertices.append((*point, vertices[diagonal[0]][2]))
    kept = [(face, uv) for i, (face, uv) in enumerate(zip(faces, uvs)) if i not in local_indices]
    new_faces = []
    cut_area = 0.0
    for tri in triangles:
        xy = [local_vertices[i] for i in tri]
        x, y = (sum(p[axis] for p in xy) / 3 for axis in (0, 1))
        a, b, c = xy
        area = ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2
        if abs(area) < 1e-7:
            raise RuntimeError('Degenerate triangle in water cell')
        if X_MIN < x < X_MAX and LANDWARD < cross_shore(x, y) < SEAWARD:
            cut_area += abs(area)
            continue
        # Transfer the source UVs per corner. The original diagonal survives.
        if area < 0:
            tri = tuple(reversed(tri))
            xy.reverse()
        for original_index in local_indices:
            source_xy = [vertices[i][:2] for i in faces[original_index]]
            weights = [barycentric(point, source_xy) for point in xy]
            if all(w is not None and min(w) >= -2e-6 for w in weights):
                uv = tuple(tuple(sum(weight * uv[axis] for weight, uv in zip(row, uvs[original_index])) for axis in (0, 1)) for row in weights)
                new_faces.append((tuple(index_lookup[i] for i in tri), uv))
                break
        else:
            raise RuntimeError('Cutout triangle crosses an original face boundary')
    expected_cut_area = (X_MAX - X_MIN) * (SEAWARD - LANDWARD)
    if not isclose(cut_area, expected_cut_area, abs_tol=1e-3):
        raise RuntimeError('Cutout area does not match design')
    final_faces = [face for face, _ in kept + new_faces]
    final_uvs = [uv for _, uv in kept + new_faces]
    original_boundary = {edge for edge, count in edge_counts(faces).items() if count == 1}
    counts = edge_counts(final_faces)
    boundary = {edge for edge, count in counts.items() if count == 1}
    cut_boundary = boundary - original_boundary
    if any(count > 2 for count in counts.values()) or not original_boundary <= boundary or len(cut_boundary) < 4:
        raise RuntimeError('Unexpected water boundary topology')
    degree = Counter(i for edge in cut_boundary for i in edge)
    if any(count != 2 for count in degree.values()):
        raise RuntimeError('Cutout is not closed')
    for i in degree:
        x, y, _ = vertices[i]
        distance = cross_shore(x, y)
        if not (X_MIN - 1e-5 <= x <= X_MAX + 1e-5 and LANDWARD - 1e-5 <= distance <= SEAWARD + 1e-5):
            raise RuntimeError('Unexpected boundary outside cutout')
        if min(abs(x - X_MIN), abs(x - X_MAX), abs(distance - LANDWARD), abs(distance - SEAWARD)) > 1e-5:
            raise RuntimeError('Unexpected boundary inside cutout')
    return final_faces, final_uvs, {'unchanged_source_faces': len(kept), 'cutout_m2': cut_area, 'cutout_boundary_edges': len(cut_boundary)}


def make_sheet():
    xs = guarded_axis(X_MIN - OVERLAP, X_MAX + OVERLAP)
    rows = guarded_axis(LANDWARD - OVERLAP, SEAWARD + OVERLAP)
    vertices, waves, blend = [], [], []
    for distance in rows:
        for x in xs:
            _, y = position(x, distance)
            vertices.append((x, y, WATER_Z + SHEET_LIFT))
            waves.append(((x + 10000) / 20000, (-y + 10000) / 20000))
            inside = min(x - X_MIN, X_MAX - x, distance - LANDWARD, SEAWARD - distance)
            envelope = max(0, min(1, 1 + inside / OVERLAP))
            # Increase opacity over the join to opaque water, except at the dry-sand side.
            seam_distance = min(x - X_MIN, X_MAX - x, SEAWARD - distance)
            seam_opacity = max(0, min(1, 1 - seam_distance / 1.5))
            # Unreal's FBX import flips V for DirectX, including on UV1.
            blend.append((envelope, 1 - seam_opacity))
    faces = []
    for j in range(len(rows) - 1):
        for i in range(len(xs) - 1):
            a = j * len(xs) + i
            b, c = a + 1, a + len(xs)
            faces.extend(((a, b, c), (b, c + 1, c)))
    return vertices, faces, [[waves[i] for i in face] for face in faces], [[blend[i] for i in face] for face in faces]


def export(name, vertices, faces, wave_uvs, blend_uvs=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for layer_name, uvs in (('UVMap', wave_uvs), ('TrialBlend', blend_uvs)):
        if uvs is not None:
            layer = mesh.uv_layers.new(name=layer_name)
            for polygon, uv in zip(mesh.polygons, uvs):
                for loop_index, coordinate in zip(polygon.loop_indices, uv):
                    layer.data[loop_index].uv = coordinate
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    result = bpy.ops.export_scene.fbx(filepath=str(OUTPUT / (name + '.fbx')), use_selection=True,
                                     object_types={'MESH'}, axis_forward='-Y', axis_up='Z',
                                     apply_unit_scale=True, add_leaf_bones=False)
    if 'FINISHED' not in result:
        raise RuntimeError('Trial FBX export failed')


def main():
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError('Use a fresh Blender background process with --factory-startup')
    if OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite existing trial {OUTPUT}')
    terrain_report = verify_terrain_support()
    vertices, faces, uvs = load_source()
    faces, uvs, topology = cut_opening(vertices, faces, uvs)
    sheet_vertices, sheet_faces, sheet_uvs, blend_uvs = make_sheet()
    OUTPUT.mkdir()
    export('swash_trial_ocean_cutout', vertices, faces, uvs)
    export('swash_trial_optical_sheet', sheet_vertices, sheet_faces, sheet_uvs, blend_uvs)
    report = {
        'source': INPUT.relative_to(ROOT).as_posix(),
        'opaque_faces': len(faces), 'sheet_faces': len(sheet_faces),
        'sheet_overlap_m_in_parameter_space': OVERLAP, 'sheet_lift_cm': SHEET_LIFT * 100,
        'terrain': terrain_report, 'topology': topology,
        'limitations': 'Static visual experiment. Terrain probes are discrete, offshore source coverage and appearance are unverified, and water heights are artistic.',
    }
    (OUTPUT / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
