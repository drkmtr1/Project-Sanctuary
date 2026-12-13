"""Close the bounded opening between the two Lanikai terrain connectors.

The closure follows the existing boundary edges exactly. A separate copy
of the supported floor tapers a local adjustment onto the north connector.
CUDEM supports the interpolation area, but the vertical datums are unaligned.
"""

from collections import Counter, defaultdict
import json

import numpy as np
import shapely
from shapely.geometry import Point, box

from build_lanikai_outer_terrain_experiment import (
    OUTPUT as OUTER_TERRAIN,
    OLDER_FLOOR,
    OLDER_STITCH,
    polygons,
    subset_faces,
    write_mesh,
)
from build_lanikai_shallow_floor_experiment import offshore_heights
from build_lanikai_shore_smooth_experiment import DERIVED, read_mesh, smoothstep


OUTPUT = DERIVED / "noaa_10335_lanikai_north_seam_floor_experiment"
BOUNDS = (1334.0, -653.0, 1349.0, -634.0)
GAP_POINT = (1341.0, -647.0)
JOIN_XY = (1344.1, -649.11)
CORRECTION_RADIUS_M = 6.0
KNOWN_FINE_OMISSION = (1408.1, -726.11, 1408.6, -725.61)
LAND = (
    OLDER_STITCH,
    DERIVED / "noaa_10335_lanikai_shore_smooth_experiment/lanikai_1m_inset_smooth.obj",
    DERIVED / "noaa_10335_lanikai_shore_smooth_experiment/shore_corner_triangles_smooth.obj",
    OUTER_TERRAIN / "aoi_10m_outer_cutout.obj",
    OUTER_TERRAIN / "outer_lanikai_1m.obj",
    OUTER_TERRAIN / "outer_lanikai_stitch.obj",
)


def mesh_edges(vertices, faces):
    count = Counter()
    for face in faces:
        a, b, c = map(tuple, vertices[face])
        count.update(tuple(sorted((x, y))) for x, y in ((a, b), (b, c), (c, a)))
    return count


def face_grades(points):
    normals = np.cross(points[..., 1, :] - points[..., 0, :], points[..., 2, :] - points[..., 0, :])
    return np.linalg.norm(normals[..., :2], axis=-1) / np.abs(normals[..., 2])


def correct_floor(vertices, land_vertices):
    target, = {point[2] for point in land_vertices if point[:2] == JOIN_XY}
    distances = np.linalg.norm(vertices[:, :2] - JOIN_XY, axis=1)
    center, = np.flatnonzero(distances < 1e-8)
    offset = target - vertices[center, 2]
    if not 0.5 < offset < 0.7:
        raise RuntimeError("Unexpected height mismatch at the connector")
    delta = offset * smoothstep(1 - distances / CORRECTION_RADIUS_M)
    for index in np.flatnonzero(delta):
        if tuple(vertices[index]) in land_vertices:
            delta[index] = 0
    corrected = vertices.copy()
    corrected[:, 2] = np.round(corrected[:, 2] + delta, 3)
    if corrected[center, 2] != target:
        raise RuntimeError("Floor adjustment did not match the land vertex")
    return corrected


def orient(face, vertices):
    xy = vertices[list(face), :2]
    ab = xy[1] - xy[0]
    ac = xy[2] - xy[0]
    return tuple(face) if ab[0] * ac[1] - ab[1] * ac[0] > 0 else (face[0], face[2], face[1])


def reduce_steep_faces(vertices, faces):
    """Flip local internal diagonals when the worst of the two grades drops."""
    faces = [orient(face, vertices) for face in faces]
    for _ in range(len(faces)):
        adjacency = defaultdict(list)
        for index, (a, b, c) in enumerate(faces):
            for x, y in ((a, b), (b, c), (c, a)):
                adjacency[tuple(sorted((x, y)))].append(index)
        for (a, b), pair in sorted(adjacency.items()):
            if len(pair) != 2:
                continue
            i, j = pair
            c, = set(faces[i]) - {a, b}
            d, = set(faces[j]) - {a, b}
            if c == d:
                continue
            p, q, r, s = vertices[[a, b, c, d], :2]
            if not shapely.LineString((p, q)).crosses(shapely.LineString((r, s))):
                continue
            replacement = [orient(face, vertices) for face in ((c, d, a), (d, c, b))]
            old_worst = max(face_grades(vertices[[faces[i], faces[j]]]))
            new_worst = max(face_grades(vertices[replacement]))
            if new_worst + 1e-6 < old_worst:
                faces[i], faces[j] = replacement
                break
        else:
            return np.asarray(faces)
    raise RuntimeError("Local diagonal optimization did not converge")


def audit_cudem(gap):
    low = np.floor(gap.bounds[:2]).astype(int)
    high = np.ceil(gap.bounds[2:]).astype(int)
    # Test the 1 m source guide cells whose interiors intersect the patch.
    data = offshore_heights(low, np.zeros(2, dtype=int), high - low)
    values = []
    for row, col in np.ndindex(data.shape):
        x, y = low + (col, row)
        area = gap.intersection(box(x - 0.5, y - 0.5, x + 0.5, y + 0.5)).area
        if area > 1e-8:
            values.append(float(data[row, col]))
    if not values or not np.isfinite(values).all() or max(values) > 0.15:
        raise RuntimeError("The hole is not fully supported by shallow CUDEM guide cells")
    return {"cells": len(values), "min_m": min(values), "max_m": max(values)}


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite seam floor trial: {OUTPUT}")
    low, high = np.asarray(BOUNDS[:2]), np.asarray(BOUNDS[2:])
    occupancy = []
    land_vertices = set()
    inherited_edges = Counter()
    for path in LAND:
        vertices, faces = read_mesh(path)
        near = faces[subset_faces(vertices, faces, low - 10, high + 10)]
        land_vertices.update(map(tuple, vertices[np.unique(near)]))
        inherited_edges += mesh_edges(vertices, near)
        occupancy.extend(polygons(vertices, near))
    floor, floor_faces = read_mesh(OLDER_FLOOR)
    corrected = correct_floor(floor, land_vertices)
    near = floor_faces[subset_faces(floor, floor_faces, low - 10, high + 10)]
    inherited_edges += mesh_edges(corrected, near)
    occupancy.extend(polygons(corrected, near))
    occupied = shapely.union_all(occupancy)
    holes = shapely.get_parts(box(*BOUNDS).difference(occupied))
    gap, = [part for part in holes if part.covers(Point(GAP_POINT))]
    if not 40 < gap.area < 50 or gap.boundary.intersects(box(*BOUNDS).boundary):
        raise RuntimeError("The candidate is not the expected fully enclosed opening")
    cudem = audit_cudem(gap)

    xy_to_xyz = defaultdict(set)
    available = land_vertices | set(map(tuple, corrected[np.unique(near)]))
    for x, y, z in available:
        xy_to_xyz[x, y].add(z)
    vertices = []
    for x, y in list(gap.exterior.coords)[:-1]:
        z, = xy_to_xyz[x, y]
        vertices.append((x, y, z))
    vertices = np.asarray(vertices)
    index = {tuple(point[:2]): i for i, point in enumerate(vertices)}
    faces = [
        [index[tuple(point)] for point in np.asarray(triangle.exterior.coords)[:3]]
        for triangle in shapely.get_parts(shapely.constrained_delaunay_triangles(gap))
    ]
    faces = reduce_steep_faces(vertices, faces)
    incidence = mesh_edges(vertices, faces)
    exterior = {edge for edge, count in incidence.items() if count == 1}
    if any(inherited_edges[edge] != 1 for edge in exterior):
        raise RuntimeError("At least one closure edge is not attached exactly once")
    if any(count + inherited_edges[edge] != 2 for edge, count in incidence.items()):
        raise RuntimeError("The closure introduced a nonmanifold edge")
    triangles = polygons(vertices, faces)
    area = sum(shapely.area(triangles))
    filled = shapely.union_all(triangles)
    if abs(area - filled.area) > 1e-8 or filled.intersection(occupied).area > 1e-8:
        raise RuntimeError("The closure overlaps existing faces or itself")
    if filled.symmetric_difference(gap).area > 1e-8:
        raise RuntimeError("The closure leaves part of the local opening unfilled")
    if filled.intersects(box(*KNOWN_FINE_OMISSION)):
        raise RuntimeError("The separate source no-data cell is outside this patch")
    changed = corrected[:, 2] != floor[:, 2]
    affected = floor_faces[changed[floor_faces].any(axis=1)]
    floor_grades = face_grades(corrected[affected])
    grades = face_grades(vertices[faces])
    report = {
        "gap_area_m2": gap.area,
        "vertices": len(vertices),
        "triangles": len(faces),
        "exact_shared_perimeter_edges": len(exterior),
        "overlap_m2": round(filled.intersection(occupied).area, 8),
        "nonmanifold_edges": 0,
        "closure_max_grade": round(float(grades.max()), 4),
        "closure_grade_p95": round(float(np.percentile(grades, 95)), 4),
        "floor_changed_vertices": int(changed.sum()),
        "floor_adjustment_radius_m": CORRECTION_RADIUS_M,
        "floor_max_height_adjustment_m": round(float(np.max(corrected[:, 2] - floor[:, 2])), 3),
        "adjusted_floor_max_grade": round(float(floor_grades.max()), 4),
        "adjusted_floor_max_height_m": float(corrected[changed, 2].max()),
        "cudem_guide": cudem,
        "other_fine_no_data_cell_uncovered_m2": 0.25,
        "other_fine_no_data_cell_bounds_east_north_m": KNOWN_FINE_OMISSION,
        "limitations": "Small artistic interpolation. CUDEM and NOAA 10335 vertical datums differ. Rendering, walking, collision and all other shoreline patches require independent checks.",
    }
    OUTPUT.mkdir()
    write_mesh(OUTPUT / "lanikai_north_seam_floor.obj", vertices, faces)
    write_mesh(OUTPUT / "lanikai_supported_floor_adjusted.obj", corrected, floor_faces)
    report_text = json.dumps(report, indent=2)
    (OUTPUT / "seam_floor_audit.json").write_text(report_text + "\n", encoding="ascii")
    print(report_text)


if __name__ == "__main__":
    build()
