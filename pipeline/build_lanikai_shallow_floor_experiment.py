"""Bridge a bounded Lanikai no-data edge with a provisional shallow floor.

Requires the separate smoothed Lanikai inset and corner trial. The new mesh
matches their exposed edge coordinates and adds only unoccupied triangles.
NOAA CUDEM supplies offshore support; its datum is unaligned to NOAA 10335.
"""

import argparse
from collections import Counter, defaultdict, deque
import json

import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

from build_lanikai_shore_smooth_experiment import (
    DESTINATION as SMOOTH_TRIAL,
    DERIVED,
    ROOT,
    WATER_Z_M,
    read_mesh,
    smoothstep,
)


OUTPUT = DERIVED / "noaa_10335_lanikai_shallow_floor_experiment"
WIDE_END_OUTPUT = DERIVED / "noaa_10335_lanikai_shallow_floor_wide_ends_experiment"
CUDEM = ROOT / "data/raw/noaa_cudem_9428/kailua_bay_window.tif"
BED = DERIVED / "noaa_cudem_9428/bay_seabed_10m.obj"
SHORE_BOUNDS = (1140.0, -457.0, 1260.0, -350.0)  # local east / north metres
STRIP_WIDTH_M = 30
END_FADE_M = 10
WIDE_END_MINIMUM_M = 24


def edges(triangle):
    return [tuple(sorted((triangle[a], triangle[b]))) for a, b in ((0, 1), (1, 2), (2, 0))]


def load_land():
    points, faces = read_mesh(SMOOTH_TRIAL / "lanikai_1m_inset_smooth.obj")
    corners, corner_faces = read_mesh(SMOOTH_TRIAL / "shore_corner_triangles_smooth.obj")
    xy0 = points[:, :2].min(axis=0)
    grid = np.rint(points[:, :2] - xy0).astype(int)
    if not np.allclose(grid + xy0, points[:, :2], atol=1e-5, rtol=0):
        raise RuntimeError("Lanikai inset must align to its 1 m source grid")
    grid_keys = list(map(tuple, grid))
    lookup = {tuple(point): index for index, point in enumerate(points)}
    corner_index = np.array([lookup[tuple(point)] for point in corners])
    occupancy = defaultdict(set)
    incidence = Counter()
    for face in np.vstack((faces, corner_index[corner_faces])):
        tri = tuple(grid_keys[index] for index in face)
        i, j = np.min(tri, axis=0)
        if tuple(np.max(tri, axis=0)) != (i + 1, j + 1):
            raise RuntimeError("Expected each land triangle to cover one half of a grid cell")
        occupancy[i, j].add(frozenset(tri))
        incidence.update(edges(tri))
    if any(count > 2 for count in incidence.values()):
        raise RuntimeError("Unexpected nonmanifold edge in inset and corner")
    return xy0, dict(zip(grid_keys, points[:, 2])), occupancy, incidence


def offshore_heights(xy0, lo, hi):
    origin = json.loads((ROOT / "config/aoi.json").read_text())["origin_lon_lat"]
    projected_origin = np.asarray(Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin))
    west, north = xy0 + projected_origin + [lo[0] - 0.5, hi[1] + 0.5]
    raster = np.full((hi[1] - lo[1] + 1, hi[0] - lo[0] + 1), np.nan, dtype=np.float32)
    with rasterio.open(CUDEM) as source:
        reproject(
            rasterio.band(source, 1), raster,
            dst_transform=from_origin(west, north, 1, 1), dst_crs="EPSG:6634",
            dst_nodata=np.nan, resampling=Resampling.bilinear,
        )
    return raster[::-1].copy()


def coarse_seabed_heights(xy):
    """Sample the exact playable 10 m OBJ triangle planes, where they exist."""
    vertices, faces = read_mesh(BED)
    origin = vertices[:, :2].min(axis=0)
    coordinates = np.rint((vertices[:, :2] - origin) / 10).astype(int)
    if not np.allclose(origin + 10 * coordinates, vertices[:, :2], atol=1e-5, rtol=0):
        raise RuntimeError("Expected the playable seabed to be on a 10 m sample grid")
    keys = np.floor((xy - origin) / 10).astype(int)
    lo, hi = keys.min(axis=0), keys.max(axis=0)
    cells = np.min(coordinates[faces], axis=1)
    near = (cells >= lo).all(axis=1) & (cells <= hi).all(axis=1)
    lookup = defaultdict(list)
    for cell, xyz in zip(cells[near], vertices[faces[near]]):
        lookup[tuple(cell)].append(xyz)
    result = np.full(len(xy), np.nan)
    for index, (point, key) in enumerate(zip(xy, keys)):
        for a, b, c in lookup[tuple(key)]:
            u, v = np.linalg.solve(np.column_stack((b[:2] - a[:2], c[:2] - a[:2])), point - a[:2])
            if u >= -1e-8 and v >= -1e-8 and u + v <= 1 + 1e-8:
                result[index] = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])
                break
    return result


def triangle_pair(i, j, existing):
    sw, se, nw, ne = (i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)
    for pair in (((sw, ne, nw), (sw, se, ne)), ((sw, se, nw), (se, ne, nw))):
        if existing.issubset({frozenset(tri) for tri in pair}):
            return [tri for tri in pair if frozenset(tri) not in existing]
    raise RuntimeError("Existing cell triangles have incompatible diagonals")


def main(wide_ends=False):
    output_path = WIDE_END_OUTPUT if wide_ends else OUTPUT
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {output_path}")
    xy0, land, occupied, land_edges = load_land()
    left, bottom, right, top = SHORE_BOUNDS
    anchors = set()
    attachment_edges = set()
    for edge, incidence in land_edges.items():
        if incidence != 1:
            continue
        xy = np.asarray(edge) + xy0
        if ((xy >= (left, bottom)) & (xy <= (right, top))).all() and max(land[key] for key in edge) <= 0.97:
            attachment_edges.add(edge)
            anchors.update(edge)
    if not anchors:
        raise RuntimeError("No supported shallow boundary in the trial window")

    lo = np.floor(np.array([left, bottom]) - xy0 - STRIP_WIDTH_M).astype(int)
    hi = np.ceil(np.array([right, top]) - xy0 + STRIP_WIDTH_M).astype(int)
    cudem = offshore_heights(xy0, lo, hi)
    support = np.isfinite(cudem) & (cudem < -0.15)
    grid = np.argwhere(support)[:, ::-1] + lo
    default_z = cudem[support]
    # Search a bounded set of edge vertices so the entry adjusts gradually
    # to local terrain. A weighted height average limits gridwise ridges.
    anchor_grid = np.array(sorted(anchors))
    anchor_z = np.array([land[tuple(key)] for key in anchor_grid])
    distances = np.linalg.norm(grid[:, None, :] - anchor_grid[None, :, :], axis=2)
    near = distances.argmin(axis=1)
    distance = distances[np.arange(len(grid)), near]
    e, n = (anchor_grid + xy0).T
    end_distance = np.minimum.reduce((e - left, right - e, n - bottom, top - n))
    minimum_width = WIDE_END_MINIMUM_M if wide_ends else 3
    anchor_width = minimum_width + (STRIP_WIDTH_M - minimum_width) * smoothstep(end_distance / END_FADE_M)
    if wide_ends:
        # Interpolate neighboring widths along jagged land edges so the
        # same depth drop cannot be squeezed into a narrow final cell.
        weights = np.exp(-(distances - distance[:, None]) / 1.2)
        width = weights @ anchor_width / weights.sum(axis=1)
    else:
        width = anchor_width[near]
    selected = distance <= width
    grid, distance, width, default_z = grid[selected], distance[selected], width[selected], default_z[selected]
    distances = distances[selected]
    weights = np.exp(-(distances - distance[:, None]) / 1.2)
    shore_z = weights @ anchor_z / weights.sum(axis=1)
    coarse = coarse_seabed_heights(grid + xy0)
    offshore = np.where(np.isfinite(coarse), coarse - 0.04, default_z)
    # First maintain a shallow beach-like grade. Then blend into the bed
    # and finish just below its visible geometry where they overlap.
    blend = smoothstep((distance / width - 0.22) / 0.70)
    approach = np.minimum(shore_z - 0.055 * distance, WATER_Z_M - 0.045)
    height = (1 - blend) * approach + blend * offshore
    fill = {tuple(key): round(float(z), 3) for key, z in zip(grid, height) if tuple(key) not in land}
    elevations = {**fill, **{key: land[key] for key in anchors}}

    candidates = []
    for i in range(lo[0], hi[0]):
        for j in range(lo[1], hi[1]):
            for tri in triangle_pair(i, j, occupied.get((i, j), set())):
                if all(key in elevations for key in tri) and any(key in fill for key in tri):
                    candidates.append(tri)

    # Keep only components that actually connect back to the active land.
    by_edge = defaultdict(list)
    for index, tri in enumerate(candidates):
        for edge in edges(tri):
            by_edge[edge].append(index)
    seeds = {index for edge in attachment_edges for index in by_edge[edge]}
    if not seeds:
        raise RuntimeError("The floor did not attach to the source terrain")
    connected = set(seeds)
    pending = deque(seeds)
    while pending:
        index = pending.popleft()
        for edge in edges(candidates[index]):
            new_indices = set(by_edge[edge]) - connected
            connected.update(new_indices)
            pending.extend(new_indices)
    faces = [tri for index, tri in enumerate(candidates) if index in connected]
    incidence = Counter(edge for tri in faces for edge in edges(tri))
    shared = set(incidence) & set(land_edges)
    if shared - attachment_edges or any(incidence[edge] + land_edges[edge] > 2 for edge in shared):
        raise RuntimeError("Floor introduced an unexpected shared or nonmanifold edge")
    if any(incidence[edge] > 2 for edge in incidence):
        raise RuntimeError("Floor has nonmanifold edges")
    keys = sorted({key for tri in faces for key in tri})
    vertex_ids = {key: index + 1 for index, key in enumerate(keys)}
    fill_edges = {edge for edge in incidence if any(key in fill for key in edge)}
    grade_samples = [
        (np.asarray([a, b]).mean(axis=0) + xy0,
         abs(elevations[a] - elevations[b]) / np.linalg.norm(np.subtract(a, b)))
        for a, b in fill_edges
    ]
    grades = [grade for _, grade in grade_samples]
    end_grades = [
        grade for (east, north), grade in grade_samples
        if east <= left + 15 or north <= bottom + 15
    ]
    seam_vertices = {key for edge in shared for key in edge}
    report = {
        "shore_window_local_east_north_m": SHORE_BOUNDS,
        "minimum_terminal_width_m": minimum_width,
        "maximum_strip_width_m": STRIP_WIDTH_M,
        "source": CUDEM.relative_to(ROOT).as_posix(),
        "vertices": len(keys),
        "triangles": len(faces),
        "shared_exact_land_edges": len(shared),
        "eligible_unjoined_land_edges": len(attachment_edges - shared),
        "maximum_shared_vertex_vertical_error_m": max(abs(elevations[key] - land[key]) for key in seam_vertices),
        "maximum_grade_on_edges_to_new_vertices": round(max(grades), 4),
        "grade_p95_on_edges_to_new_vertices": round(float(np.percentile(grades, 95)), 4),
        "terminal_edge_sample_count": len(end_grades),
        "max_terminal_edge_grade": round(max(end_grades), 4),
        "p95_terminal_edge_grade": round(float(np.percentile(end_grades, 95)), 4),
        "maximum_new_vertex_height_m": max(elevations[key] for key in keys if key in fill),
        "area_floor_m2": len(faces) * 0.5,
        "limits": ("Bounded artistic depth transition using NOAA CUDEM local MSL and NOAA 10335 NAVD88. "
                   "The datums remain unaligned. Geometry outside the strip and render and collision behavior "
                   "require independent checks. Existing noncolliding coarse seabed still renders offshore."),
    }
    output_path.mkdir(exist_ok=False)
    with (output_path / "lanikai_shallow_floor.obj").open("x", encoding="ascii", newline="\n") as output:
        output.write("# Provisional Lanikai shallow floor. Local east, north, height in metres.\n")
        for key in keys:
            x, y = np.asarray(key) + xy0
            output.write(f"v {x:.3f} {y:.3f} {elevations[key]:.3f}\n")
        for tri in faces:
            a, b, c = (vertex_ids[key] for key in tri)
            output.write(f"f {a} {b} {c}\n")
    report_text = json.dumps(report, indent=2)
    (output_path / "floor_audit.json").write_text(report_text + "\n", encoding="ascii")
    print(report_text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wide-ends", action="store_true", help="Generate a separate floor with gentler terminal grades")
    main(wide_ends=parser.parse_args().wide_ends)
