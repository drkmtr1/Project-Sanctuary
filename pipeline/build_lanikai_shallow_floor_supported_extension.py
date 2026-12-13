"""Build a bounded Lanikai floor without overlapping adjacent land.

This trial allows finite CUDEM values just above local MSL only within 2.5 m
of a low NOAA land edge. The sources use unaligned vertical datums; the
deposit profile is an artistic approximation, not measured bathymetry.
"""

from collections import Counter, defaultdict, deque
import json

import numpy as np
import shapely
from shapely.strtree import STRtree

from build_lanikai_shallow_floor_experiment import (
    CUDEM,
    DERIVED,
    END_FADE_M,
    ROOT,
    STRIP_WIDTH_M,
    WATER_Z_M,
    WIDE_END_MINIMUM_M,
    coarse_seabed_heights,
    edges,
    load_land,
    offshore_heights,
    read_mesh,
    smoothstep,
    triangle_pair,
)


OUTPUT = DERIVED / "noaa_10335_lanikai_shallow_floor_supported_extension_experiment"
BOUNDS = (1140.0, -650.0, 1340.0, -350.0)
OFFSHORE_LIMIT_M = -0.15
EDGE_LIMIT_M = 0.15
EDGE_RADIUS_M = 2.5
LAND_MESHES = (
    DERIVED / "noaa_10335_lanikai_experiment/lanikai_stitch.obj",
    DERIVED / "noaa_10335_lanikai_cutout_experiment/aoi_10m.obj",
)


def inherited_land_polygons(lo, hi):
    meshes = []
    for path in LAND_MESHES:
        vertices, faces = read_mesh(path)
        xy = vertices[faces, :2]
        nearby = ((xy.min(axis=1) < hi) & (xy.max(axis=1) > lo)).all(axis=1)
        meshes.append(xy[nearby])
    return shapely.polygons(np.concatenate(meshes))


def positive_area_overlaps(polygons, land_polygons):
    polygon_ids, land_ids = STRtree(land_polygons).query(polygons, predicate="intersects")
    area = shapely.area(shapely.intersection(polygons[polygon_ids], land_polygons[land_ids]))
    return set(polygon_ids[area > 1e-8])


def make_fill(xy0, land, anchor_keys, lo, hi, cudem):
    support = np.isfinite(cudem) & (cudem <= EDGE_LIMIT_M)
    grid = np.argwhere(support)[:, ::-1] + lo
    source_heights = cudem[support]
    anchors = np.asarray(sorted(anchor_keys))
    anchor_z = np.asarray([land[tuple(key)] for key in anchors])
    left, bottom, right, top = BOUNDS
    east, north = (anchors + xy0).T
    edge_distance = np.minimum.reduce((east - left, right - east, north - bottom, top - north))
    anchor_width = WIDE_END_MINIMUM_M + (STRIP_WIDTH_M - WIDE_END_MINIMUM_M) * smoothstep(edge_distance / END_FADE_M)
    chunks = []
    for start in range(0, len(grid), 4096):
        points = grid[start:start + 4096]
        raw = source_heights[start:start + 4096]
        distances = np.linalg.norm(points[:, None, :] - anchors[None, :, :], axis=2)
        distance = distances.min(axis=1)
        weights = np.exp(-(distances - distance[:, None]) / 1.2)
        counts = weights.sum(axis=1)
        width = weights @ anchor_width / counts
        shore_z = weights @ anchor_z / counts
        allow_near = (distance <= EDGE_RADIUS_M) & (raw >= OFFSHORE_LIMIT_M)
        selected = (distance <= width) & ((raw < OFFSHORE_LIMIT_M) | allow_near)
        chunks.append(tuple(values[selected] for values in (points, distance, width, shore_z, raw, allow_near)))
    points, distance, width, shore_z, raw, allow_near = (
        np.concatenate(column) for column in zip(*chunks)
    )
    coarse = coarse_seabed_heights(points + xy0)
    offshore = np.where(np.isfinite(coarse), coarse - 0.04, raw)
    blend = smoothstep((distance / width - 0.22) / 0.70)
    approach = np.minimum(shore_z - 0.055 * distance, WATER_Z_M - 0.045)
    height = (1 - blend) * approach + blend * offshore
    fill = {}
    near_edge_keys = set()
    for point, elevation, extra in zip(points, height, allow_near):
        key = tuple(point)
        if key not in land:
            fill[key] = round(float(elevation), 3)
            if extra:
                near_edge_keys.add(key)
    return fill, near_edge_keys


def connected_faces(candidates, attachment_edges):
    by_edge = defaultdict(list)
    for index, tri in enumerate(candidates):
        for edge in edges(tri):
            by_edge[edge].append(index)
    reached = {index for edge in attachment_edges for index in by_edge[edge]}
    if not reached:
        raise RuntimeError("Floor did not attach to land")
    pending = deque(reached)
    while pending:
        index = pending.popleft()
        for edge in edges(candidates[index]):
            added = set(by_edge[edge]) - reached
            reached.update(added)
            pending.extend(added)
    return [tri for index, tri in enumerate(candidates) if index in reached]


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    xy0, land, occupied, land_edges = load_land()
    left, bottom, right, top = BOUNDS
    attachment_edges = {
        edge for edge, incidence in land_edges.items()
        if incidence == 1 and max(land[key] for key in edge) <= 0.97
        and ((np.asarray(edge) + xy0 >= (left, bottom)) & (np.asarray(edge) + xy0 <= (right, top))).all()
    }
    anchors = {key for edge in attachment_edges for key in edge}
    lo = np.floor(np.asarray([left, bottom]) - xy0 - STRIP_WIDTH_M).astype(int)
    hi = np.ceil(np.asarray([right, top]) - xy0 + STRIP_WIDTH_M).astype(int)
    cudem = offshore_heights(xy0, lo, hi)
    fill, near_edge_keys = make_fill(xy0, land, anchors, lo, hi, cudem)
    elevations = {**fill, **{key: land[key] for key in anchors}}

    candidates = []
    for i in range(lo[0], hi[0]):
        for j in range(lo[1], hi[1]):
            for tri in triangle_pair(i, j, occupied.get((i, j), set())):
                if all(key in elevations for key in tri) and any(key in fill for key in tri):
                    candidates.append(tri)
    protected_polygons = inherited_land_polygons(lo + xy0, hi + xy0)
    blocked = positive_area_overlaps(shapely.polygons(np.asarray(candidates) + xy0), protected_polygons)
    blocked_edges = {edge for index in blocked for edge in edges(candidates[index])}
    permitted = [tri for index, tri in enumerate(candidates) if index not in blocked]
    faces = connected_faces(permitted, attachment_edges)
    incidence = Counter(edge for tri in faces for edge in edges(tri))
    shared = incidence.keys() & land_edges.keys()
    if any(count > 2 for count in incidence.values()) or shared - attachment_edges:
        raise RuntimeError("Unexpected shared or nonmanifold edge")
    if any(incidence[edge] + land_edges[edge] != 2 for edge in shared):
        raise RuntimeError("Nonmanifold floor/land seam")
    triangles = np.asarray(faces)
    ab, ac = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    if np.any(ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0] <= 0):
        raise RuntimeError("Nonpositive triangle winding")
    if positive_area_overlaps(shapely.polygons(triangles + xy0), protected_polygons):
        raise RuntimeError("Floor overlaps adjacent protected land")
    keys = sorted({key for tri in faces for key in tri})
    vertex_ids = {key: index + 1 for index, key in enumerate(keys)}
    used_near = near_edge_keys.intersection(keys)
    fill_edges = [edge for edge in incidence if any(key in fill for key in edge)]
    grades = [abs(elevations[a] - elevations[b]) / np.linalg.norm(np.subtract(a, b)) for a, b in fill_edges]
    unjoined = attachment_edges - shared
    coordinates = np.asarray([((np.asarray(edge) + xy0).mean(axis=0)).tolist() for edge in sorted(unjoined)])
    report = {
        "window_local_east_north_m": BOUNDS,
        "source": CUDEM.relative_to(ROOT).as_posix(),
        "offshore_support_max_m": OFFSHORE_LIMIT_M,
        "edge_support_max_m": EDGE_LIMIT_M,
        "edge_support_radius_m": EDGE_RADIUS_M,
        "triangles": len(faces),
        "vertices": len(keys),
        "near_edge_vertices_added": len(used_near),
        "shared_exact_land_edges": len(shared),
        "unjoined_eligible_edges": len(unjoined),
        "unjoined_edges_touching_protected_overlap": len(unjoined & blocked_edges),
        "unjoined_edge_midpoints_east_north_m": coordinates.round(3).tolist(),
        "overlapping_land_faces_rejected": len(blocked),
        "remaining_overlap_with_stitch_and_aoi_land_m2": 0,
        "maximum_grade_on_edges_to_new_vertices": round(max(grades), 4),
        "grade_p95_on_edges_to_new_vertices": round(float(np.percentile(grades, 95)), 4),
        "limits": "Artistic estimate using source data with unaligned vertical datums. Rendering and collision require Unreal verification.",
    }
    OUTPUT.mkdir()
    with (OUTPUT / "lanikai_shallow_floor.obj").open("x", encoding="ascii", newline="\n") as out:
        out.write("# Lanikai shallow floor extension; local east, north, and height in metres.\n")
        for key in keys:
            x, y = np.asarray(key) + xy0
            out.write(f"v {x:.3f} {y:.3f} {elevations[key]:.3f}\n")
        for tri in faces:
            a, b, c = (vertex_ids[key] for key in tri)
            out.write(f"f {a} {b} {c}\n")
    report_text = json.dumps(report, indent=2)
    (OUTPUT / "floor_audit.json").write_text(report_text + "\n", encoding="ascii")
    print(report_text)


if __name__ == "__main__":
    build()
