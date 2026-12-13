"""Smooth low Lanikai terrain for an isolated shoreline rendering trial.

Source coordinates, triangle connectivity and missing areas stay fixed.
Heights in a small window are an artistic resampling of the 1 m NOAA mesh.
"""

import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data/derived"
INSET = DERIVED / "noaa_10335_lanikai_experiment/lanikai_1m_inset.obj"
STITCH = DERIVED / "noaa_10335_lanikai_experiment/lanikai_stitch.obj"
CORNERS = DERIVED / "noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj"
DESTINATION = DERIVED / "noaa_10335_lanikai_shore_smooth_experiment"
BOUNDS = (1140.0, -460.0, 1260.0, -350.0)  # local east / north metres
TAPER_M = 10.0
SIGMA_M = 1.5
MAX_DELTA_M = 0.20
WATER_Z_M = 0.825


def read_mesh(path):
    vertices = []
    triangles = []
    for row in path.read_text(encoding="ascii").splitlines():
        parts = row.split()
        if parts and parts[0] == "v":
            vertices.append(tuple(map(float, parts[1:])))
        elif parts and parts[0] == "f":
            triangles.append(tuple(int(index) - 1 for index in parts[1:]))
    points = np.asarray(vertices)
    faces = np.asarray(triangles)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError(f"Expected three finite coordinates per vertex: {path.name}")
    if faces.ndim != 2 or faces.shape[1] != 3 or faces.min() < 0 or faces.max() >= len(points):
        raise ValueError(f"Expected valid triangles: {path.name}")
    return points, faces


def write_mesh(path, vertices, faces):
    with path.open("x", encoding="ascii", newline="\n") as output:
        output.write("# Lanikai shoreline smoothing trial. Local east, north and height in metres.\n")
        for x, y, z in vertices:
            output.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for a, b, c in faces + 1:
            output.write(f"f {a} {b} {c}\n")


def smoothstep(value):
    value = np.clip(value, 0.0, 1.0)
    return value**2 * (3.0 - 2.0 * value)


def smooth_heights(points, pin):
    offsets = points[:, :2] - points[:, :2].min(axis=0)
    grid_xy = np.rint(offsets).astype(int)
    if not np.allclose(offsets, grid_xy, atol=0.001, rtol=0.0):
        raise ValueError("Expected the Lanikai inset on its 1 m grid")
    x_index, y_index = grid_xy.T
    east, north, z = points.T
    shape = (y_index.max() + 1, x_index.max() + 1)
    raster = np.zeros(shape)
    support = np.zeros(shape)
    raster[y_index, x_index] = z
    support[y_index, x_index] = 1
    if np.count_nonzero(support) != len(points):
        raise ValueError("Expected unique grid vertices")

    radius = int(np.ceil(3 * SIGMA_M))
    offsets = np.arange(-radius, radius + 1)
    weights = np.exp(-0.5 * (offsets / SIGMA_M) ** 2)
    for axis in (0, 1):
        raster = np.apply_along_axis(np.convolve, axis, raster, weights, mode="same")
        support = np.apply_along_axis(np.convolve, axis, support, weights, mode="same")
    smoothed = raster[y_index, x_index] / support[y_index, x_index]

    left, bottom, right, top = BOUNDS
    distance_to_boundary = np.minimum.reduce((east - left, right - east, north - bottom, top - north))
    window = smoothstep(distance_to_boundary / TAPER_M)
    height_weight = smoothstep((z - 0.50) / 0.10) * smoothstep((1.25 - z) / 0.30)
    change = np.clip(smoothed - z, -MAX_DELTA_M, MAX_DELTA_M) * window * height_weight
    change[pin] = 0
    return np.round(z + change, 3)


def waterline_stats(vertices, faces):
    xyz = vertices[faces]
    xy = xyz[:, :, :2]
    z = xyz[:, :, 2]
    mean_xy = xy.mean(axis=1)
    east, north = mean_xy.T
    west, south, east_bound, north_bound = BOUNDS
    inside = (east >= west) & (east <= east_bound) & (north >= south) & (north <= north_bound)
    crosses = inside & (z.min(axis=1) < WATER_Z_M) & (z.max(axis=1) > WATER_Z_M)
    xy_step = np.linalg.norm(xy[crosses] - np.roll(xy[crosses], 1, axis=1), axis=2)
    z_step = np.abs(z[crosses] - np.roll(z[crosses], 1, axis=1))
    slope = (z_step / xy_step).max(axis=1)

    edges = np.vstack((faces[:, (0, 1)], faces[:, (0, 2)], faces[:, (1, 2)]))
    points_above_water = set(np.flatnonzero(vertices[:, 2] > WATER_Z_M))
    neighbors = {}
    for u, v in edges:
        if u in points_above_water and v in points_above_water:
            neighbors.setdefault(u, set()).add(v)
            neighbors.setdefault(v, set()).add(u)
    pending = points_above_water.intersection(np.unique(faces))
    local_small_groups = 0
    while pending:
        group = [pending.pop()]
        for point in group:
            new_points = pending.intersection(neighbors.get(point, ()))
            pending.difference_update(new_points)
            group.extend(new_points)
        if len(group) <= 40:
            peak = max(group, key=lambda index: vertices[index, 2])
            x, y, _ = vertices[peak]
            if west <= x <= east_bound and south <= y <= north_bound:
                local_small_groups += 1
    return {
        "faces_crossing_preview_water_height": int(crosses.sum()),
        "crossing_faces_with_edge_over_10_percent_grade": int((slope > 0.10).sum()),
        "above_water_groups_with_at_most_40_vertices_peaking_in_window": local_small_groups,
    }


def main():
    inset, inset_faces = read_mesh(INSET)
    stitch, _ = read_mesh(STITCH)
    corners, corner_faces = read_mesh(CORNERS)
    inset_indices = {tuple(vertex): index for index, vertex in enumerate(inset)}
    pinned_indices = np.asarray(
        sorted(inset_indices[point] for point in map(tuple, stitch) if point in inset_indices),
        dtype=int,
    )
    if len(pinned_indices) == 0:
        raise RuntimeError("Expected shared coordinates at the Lanikai stitch")
    corner_indices = np.asarray([inset_indices[tuple(vertex)] for vertex in corners], dtype=int)

    trial = inset.copy()
    trial[:, 2] = smooth_heights(inset, pinned_indices)
    changed_corners = trial[corner_indices]
    dz = trial[:, 2] - inset[:, 2]
    if np.any(dz[pinned_indices]) or np.abs(dz).max() > MAX_DELTA_M + 0.0001:
        raise RuntimeError("Failed the seam or height constraint")

    if DESTINATION.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {DESTINATION}")
    DESTINATION.mkdir()
    write_mesh(DESTINATION / "lanikai_1m_inset_smooth.obj", trial, inset_faces)
    write_mesh(DESTINATION / "shore_corner_triangles_smooth.obj", changed_corners, corner_faces)
    # Express corner faces using inset vertex IDs to count seam-connected groups
    # across both actors and the exact shared coordinates.
    all_local_faces = np.vstack((inset_faces, corner_indices[corner_faces]))
    report = {
        "window_local_east_north_m": BOUNDS,
        "window_taper_m": TAPER_M,
        "gaussian_sigma_m": SIGMA_M,
        "height_limit_m": MAX_DELTA_M,
        "static_preview_water_height_m": WATER_Z_M,
        "inset_vertices": len(inset),
        "inset_triangles": len(inset_faces),
        "corner_triangles": len(corner_faces),
        "stitch_vertices_pinned": len(pinned_indices),
        "inset_vertices_adjusted": int(np.count_nonzero(dz)),
        "corner_vertices_adjusted": int(np.count_nonzero(dz[corner_indices])),
        "maximum_applied_height_change_m": round(float(np.abs(dz).max()), 3),
        "before": waterline_stats(inset, all_local_faces),
        "trial": waterline_stats(trial, all_local_faces),
        "limits": (
            "Bounded artistic adjustment of local NOAA terrain heights with unchanged topology "
            "and no change to source files, water or uncovered areas. Static plane metrics ignore "
            "waves, shading and seabed. No survey, rendered comparison or collision check is implied."
        ),
    }
    report_json = json.dumps(report, indent=2)
    (DESTINATION / "trial_audit.json").write_text(report_json + "\n", encoding="ascii")
    print(report_json)


if __name__ == "__main__":
    main()
