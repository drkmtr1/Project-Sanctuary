"""Build a visible coastal toe and a collision-only continuation over CUDEM.

The rendered toe occupies gaps in the 10 m visual seabed. Beneath the
existing seabed, the separate invisible mesh carries the player's capsule
along the supported E566–579 walk corridor. NOAA vertical datums remain
unaligned, so the pinned land transition is an artistic approximation.
"""

from collections import Counter
from itertools import pairwise
import json

import numpy as np
import shapely

from build_e462_far_toe_experiment import (
    BLEND_WIDTH_M, GENTLE, HALO, MAX_SOURCE_HEIGHT_M, MAX_WIDTH_M, SHELF,
)
from build_e462_shore_floor_experiment import (
    CUDEM, DERIVED, LAND, LAND_MESHES, ORIGIN, ROOT, WATER_Z_M, edge,
    offshore_heights, project_to_edges, read_mesh, smoothstep,
)
from build_lanikai_shallow_floor_experiment import BED


OUTPUT = DERIVED / "noaa_10335_e462_far_toe_matched_experiment"
LO = np.array([532, -172])
HI = np.array([625, -119])
ROUTE_SLOPE = np.tan(np.radians(4))
ROUTE_EAST_M = (540, 620)
CORRIDOR_HALF_WIDTH_M = 3.5
GEOMETRY_GRID_M = 0.001
SAMPLE_HALO_M = 16


def local_faces(paths, halo):
    result = []
    for path in paths:
        vertices, faces = read_mesh(path)
        xyz = vertices[faces]
        xy = xyz[:, :, :2]
        near = ((xy.min(axis=1) <= ORIGIN + HI + halo)
                & (xy.max(axis=1) >= ORIGIN + LO - halo)).all(axis=1)
        result.append(xyz[near])
    return np.concatenate(result)


def polygonal(geometry):
    return [part for part in shapely.get_parts(geometry)
            if part.geom_type == "Polygon" and part.area > 0]


def opening_edges(triangles, footprint):
    counts = Counter(edge(a, b) for face in triangles
                     for a, b in zip(face, np.roll(face, -1, axis=0)))
    clip = shapely.box(*(ORIGIN + LO - 2), *(ORIGIN + HI + 2))
    result = []
    for pair, count in counts.items():
        if count != 1:
            continue
        segment = shapely.LineString(np.asarray(pair)[:, :2])
        if (clip.intersects(segment)
                and footprint.boundary.distance(segment.interpolate(0.5, normalized=True)) < 0.002):
            result.append(pair)
    return np.asarray(result)


def supported_cells():
    raster = offshore_heights(ORIGIN, LO - SAMPLE_HALO_M, HI + SAMPLE_HALO_M)
    nx, ny = HI - LO
    h = SAMPLE_HALO_M
    tile = raster[h:h + ny + 1, h:h + nx + 1]
    finite = np.isfinite(tile)
    support = finite & (tile <= MAX_SOURCE_HEIGHT_M)
    usable = support[:-1, :-1] & support[:-1, 1:] & support[1:, :-1] & support[1:, 1:]
    row, col = np.where(usable)
    corners = ORIGIN + LO + np.column_stack((col, row))

    def source_height(points):
        index = np.round(points - (ORIGIN + LO - SAMPLE_HALO_M), 7)
        cell = np.floor(index).astype(int)
        x, y = cell.T
        u, v = (index - cell).T
        weights = np.stack(((1-u)*(1-v), u*(1-v), (1-u)*v, u*v))
        values = np.stack((raster[y, x], raster[y, x+1], raster[y+1, x], raster[y+1, x+1]))
        return (weights * np.where(weights > 0, values, 0)).sum(axis=0)

    return corners, source_height, int(np.count_nonzero(~finite))


def make_bed_profile(bed, rim, source_height):
    bed_polygons = shapely.polygons(bed[:, :, :2])
    bed_tree = shapely.STRtree(bed_polygons)
    rim_xy = rim[:, :, :2].reshape(-1, 2)
    edge_offsets = rim[:, :, 2] - source_height(rim_xy).reshape(-1, 2)
    offset_edges = np.dstack((rim[:, :, :2], edge_offsets))
    slope = np.linalg.solve(bed[:, 1:, :2] - bed[:, :1, :2],
                            (bed[:, 1:, 2] - bed[:, :1, 2])[..., None])[..., 0]

    def profile(points):
        distances, offsets = project_to_edges(points, offset_edges)
        rows = np.arange(len(points))
        nearest = distances.argmin(axis=1)
        near_dist = distances[rows, nearest]
        val = source_height(points) + offsets[rows, nearest] * (1 - smoothstep(near_dist / 3))
        query, tri = bed_tree.query(shapely.points(points), predicate="covered_by")
        val[query] = bed[tri, 0, 2] + np.einsum("ij,ij->i", points[query] - bed[tri, 0, :2], slope[tri])
        # The mesh outline and the clipped cells can differ by a millimeter
        # after GEOS snapping. At the shared perimeter use the actual edge Z.
        edge_node = near_dist <= 0.001
        _, rim_height = project_to_edges(points[edge_node], rim)
        val[edge_node] = rim_height[np.arange(edge_node.sum()), nearest[edge_node]]
        return val, near_dist

    return profile


def write_mesh(path, xyz, faces):
    used = np.unique(faces)
    remap = np.zeros(len(xyz), dtype=int)
    remap[used] = np.arange(1, len(used) + 1)
    with path.open("x", encoding="ascii", newline="\n") as stream:
        stream.write("# E462 extended toe. Local east, north and height in meters.\n")
        for x, y, z in xyz[used]:
            stream.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for a, b, c in remap[faces]:
            stream.write(f"f {a} {b} {c}\n")
    return len(used)


def trace_route(surface_sets, north_offset):
    east = np.asarray(ROUTE_EAST_M, dtype=float)
    north = -139 + ROUTE_SLOPE * (east - 462) + north_offset
    line = shapely.LineString(np.column_stack((east, north)))
    intervals = []
    for name, xyz in surface_sets.items():
        clips = shapely.intersection(shapely.polygons(xyz[:, :, :2]), line)
        for face, segment in zip(xyz, clips):
            if segment.geom_type != "LineString" or segment.length < 1e-6:
                continue
            grad = np.linalg.solve(face[1:, :2] - face[0, :2], face[1:, 2] - face[0, 2])
            endpoints = sorted((x, float(face[0, 2] + (np.array([x, y]) - face[0, :2]) @ grad))
                               for x, y in segment.coords)
            intervals.append((endpoints[0], endpoints[-1], name, float(np.linalg.norm(grad))))
    intervals.sort()
    if not intervals:
        raise RuntimeError("No geometry crossed the original walk route")
    ends = [(left[1], right[0]) for left, right in pairwise(intervals)]
    changes = [(left[2], right[2], left[1], right[0])
               for left, right in pairwise(intervals) if left[2] != right[2]]
    gaps = [intervals[0][0][0] - east[0], east[1] - intervals[-1][1][0]]
    gaps.extend(b[0] - a[0] for a, b in ends)
    steepest = max(intervals, key=lambda part: part[3])
    steep_existing = [part for part in intervals if part[2] == "existing" and part[3] > 1]
    return {
        "north_offset_m": north_offset,
        "east_span_m": east.tolist(),
        "maximum_easting_gap_m": round(max(0, *gaps), 6),
        "maximum_height_step_m": round(max(abs(b[1] - a[1]) for a, b in ends), 6),
        "maximum_face_grade": round(steepest[3], 5),
        "maximum_face_grade_east_span_m": [steepest[0][0], steepest[1][0]],
        "maximum_added_face_grade": round(max(part[3] for part in intervals if part[2] != "existing"), 5),
        "first_existing_face_above_100_percent_grade_east_m": steep_existing[0][0][0] if steep_existing else None,
        "crossings": changes,
    }


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    ground_paths = [LAND / f"{name}.obj" for name in LAND_MESHES]
    ground_paths += [GENTLE / "e462_floor.obj", SHELF / "e462_route_shelf.obj",
                     DERIVED / "noaa_10335_lanikai_cutout_experiment/aoi_10m.obj",
                     DERIVED / "noaa_cudem_9428/shore_gap_waterguided_trial.obj"]
    ground = local_faces(ground_paths, HALO)
    bed = local_faces([BED], 15)
    occupied = shapely.union_all(shapely.polygons(ground[:, :, :2]), grid_size=GEOMETRY_GRID_M)
    bed_area = shapely.union_all(shapely.polygons(bed[:, :, :2]), grid_size=GEOMETRY_GRID_M)
    seam = opening_edges(ground, occupied)
    bed_rim = opening_edges(bed, bed_area)
    corners, source_height, missing = supported_cells()
    centers = corners + 0.5
    distances, _ = project_to_edges(centers, seam)
    typical = (distances.min(axis=1) <= MAX_WIDTH_M) & (centers[:, 1] <= -123.11)
    route = -139 + ROUTE_SLOPE * (centers[:, 0] - 462)
    corridor = (abs(centers[:, 1] - route) <= CORRIDOR_HALF_WIDTH_M) & (centers[:, 0] >= 540)
    west, south = corners[typical | corridor].T
    lattice = shapely.box(west, south, west + 1, south + 1)
    space = shapely.difference(lattice, occupied, grid_size=GEOMETRY_GRID_M)
    tile_surfaces = (
        shapely.difference(space, bed_area, grid_size=GEOMETRY_GRID_M),
        shapely.intersection(space, bed_area, grid_size=GEOMETRY_GRID_M),
    )
    groups = [[tri for tile in tiles for part in polygonal(tile)
               for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(part))]
              for tiles in tile_surfaces]
    footprints = [shapely.union_all(group) for group in groups]
    overlap = footprints[0].intersection(bed_area).area
    if overlap > 0.0001 or max(part.intersection(occupied).area for part in footprints) > 0.0001:
        raise RuntimeError("Proposed surfaces overlap existing terrain in their own layer")
    faces_xy = [[tuple(tuple(round(axis, 3) for axis in p) for p in triangle.exterior.coords[:3])
                 for triangle in group] for group in groups]
    points = np.array(sorted({p for faces in faces_xy for face in faces for p in face}))
    point_ids = {tuple(point): i for i, point in enumerate(points)}
    visible, hidden = [np.asarray([[point_ids[p] for p in face] for face in faces]) for faces in faces_xy]
    faces = np.vstack((visible, hidden))

    base_height = make_bed_profile(bed, bed_rim, source_height)
    seam_base, _ = base_height(seam[:, :, :2].reshape(-1, 2))
    ground_offsets = seam[:, :, 2] - seam_base.reshape(-1, 2)
    ground_dist, seam_levels = project_to_edges(points, seam)
    _, offsets = project_to_edges(points, np.dstack((seam[:, :, :2], ground_offsets)))
    idx = np.arange(len(points))
    nearest = ground_dist.argmin(axis=1)
    ground_near = ground_dist[idx, nearest]
    ground_pin = ground_near <= 0.001
    fixed = seam_levels[idx, nearest]
    if np.any((ground_dist <= 0.001) & (abs(seam_levels - fixed[:, None]) > 0.004)):
        raise RuntimeError("Conflicting elevations along the existing terrain seam")
    weights = np.exp(-(ground_dist - ground_near[:, None]) / 1.0)
    correction = (weights * offsets).sum(axis=1) / weights.sum(axis=1)
    base, bed_near = base_height(points)
    optical_rim = footprints[0].boundary.intersection(bed_area.boundary)
    optical_near = shapely.distance(optical_rim, shapely.points(points))
    # Reduce the land height correction as the toe approaches the exposed
    # bed rim. Inside the covered region the same taper keeps the hidden
    # collision continuous with its visible counterpart.
    bed_taper = smoothstep(optical_near / np.maximum(optical_near + ground_near, 1e-7))
    z = base + correction * bed_taper * (1 - smoothstep(ground_near / BLEND_WIDTH_M))
    z[ground_pin] = fixed[ground_pin]
    if not np.isfinite(z).all():
        raise RuntimeError("Missing source elevations at trial floor vertices")
    xyz = np.column_stack((points, np.round(z, 3)))
    a, b, c = xyz[faces].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    areas = abs(normal[:, 2]) / 2
    if (areas < 1e-8).any():
        raise RuntimeError("Degenerate clipped face")
    faces[normal[:, 2] < 0] = faces[normal[:, 2] < 0][:, [0, 2, 1]]
    visible, hidden = np.split(faces, [len(visible)])
    grade = np.linalg.norm(normal[:, :2], axis=1) / abs(normal[:, 2])
    bed_join = np.isin(idx, np.unique(visible)) & (bed_near <= 0.001)
    bed_differences = abs(xyz[bed_join, 2] - base[bed_join])
    bed_join_points = xyz[bed_join]
    routes = [trace_route({"existing": ground, "visible": xyz[visible], "hidden": xyz[hidden]}, offset)
              for offset in (0.0, -2.0, 2.0)]
    if any(r["maximum_easting_gap_m"] > 0.002 or r["maximum_height_step_m"] > 0.003 for r in routes):
        raise RuntimeError(f"Unjoined geometry on the expected walking routes: {routes}")
    if overlap > 0.0001 or bed_differences.max() > 0.03:
        raise RuntimeError("The optical rim no longer matches the existing visual seabed")
    audit = {
        "bathymetry_source": CUDEM.relative_to(ROOT).as_posix(),
        "visible_area_m2": round(float(footprints[0].area), 4),
        "hidden_area_m2": round(float(footprints[1].area), 4),
        "visible_overlap_with_original_seabed_m2": overlap,
        "collision_overlap_with_existing_ground_m2": float(shapely.union_all(footprints).intersection(occupied).area),
        "visible_above_water_face_area_upper_bound_m2": round(float(areas[:len(visible)][(xyz[visible, 2] > WATER_Z_M).any(axis=1)].sum()), 4),
        "original_ground_seam_length_m": round(float(shapely.union_all(footprints).boundary.intersection(occupied.boundary).length), 4),
        "visible_seabed_join_length_m": round(float(footprints[0].boundary.intersection(bed_area.boundary).length), 4),
        "maximum_original_ground_seam_error_m": round(float(abs(xyz[ground_pin, 2] - fixed[ground_pin]).max()), 5),
        "visual_bed_join_maximum_height_difference_m": round(float(bed_differences.max()), 5),
        "visual_bed_join_height_difference_p95_m": round(float(np.percentile(bed_differences, 95)), 5),
        "visual_bed_join_differences_above_5cm": [[*point, round(float(difference), 5)]
                                                  for point, difference in zip(bed_join_points, bed_differences)
                                                  if difference > 0.05],
        "maximum_grade": round(float(grade.max()), 5),
        "area_above_50_percent_grade_m2": round(float(areas[grade > 0.5].sum()), 4),
        "cudem_missing_nodes": missing,
        "routes": routes,
        "limits": "Use both meshes for collision and hide only the collision mesh. This does not change existing seabed, visual overlap inherited from prior meshes, or terrain beyond the bounded trial.",
    }
    OUTPUT.mkdir()
    for name, group in (("visible", visible), ("collision", hidden)):
        audit[f"{name}_vertices"] = write_mesh(OUTPUT / f"e462_far_toe_{name}.obj", xyz, group)
        audit[f"{name}_faces"] = len(group)
    (OUTPUT / "floor_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="ascii")
    print(json.dumps({key: value for key, value in audit.items() if key != "routes"}, indent=2))


if __name__ == "__main__":
    build()
