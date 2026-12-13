"""Fill the second E462 walk gap from measured CUDEM shelf elevations.

The compact NOAA 10335 inset ends at E512.1 along the test route. Local
CUDEM is valid beyond it. Preserve both the inset and the existing gentle
floor, and match their exact edges before blending into the sampled shelf.
"""

from collections import Counter
from itertools import pairwise
import json

import numpy as np
import shapely

from build_e462_gentle_floor_experiment import OUTPUT as GENTLE
from build_e462_shore_floor_experiment import (
    CUDEM, DERIVED, LAND, LAND_MESHES, ORIGIN, ROOT, edge, offshore_heights,
    project_to_edges, read_mesh, smoothstep,
)


OUTPUT = DERIVED / "noaa_10335_e462_route_shelf_experiment"
LO = np.array([507, -144])
HI = np.array([546, -124])
HALO = 6
ROUTE_EAST = (507.5, 542.5)
ROUTE_GRID_RISE = np.tan(np.radians(4))


def existing_meshes():
    coast = [LAND / f"{name}.obj" for name in LAND_MESHES]
    other = [DERIVED / name for name in (
        "noaa_10335_lanikai_cutout_experiment/aoi_10m.obj",
        "noaa_10335_shore/shore_1m.obj",
        "noaa_10335_shore/west_seam.obj",
        "noaa_10335_shore/south_seam.obj",
        "noaa_10335_east_seam_experiment/east_seam.obj",
        "noaa_cudem_9428/shore_gap_fallback.obj",
    )]
    local = []
    for path in (*coast, *other, GENTLE / "e462_floor.obj"):
        points, faces = read_mesh(path)
        xyz = points[faces]
        xy = xyz[:, :, :2]
        near = ((xy.min(axis=1) <= ORIGIN + HI + HALO) &
                (xy.max(axis=1) >= ORIGIN + LO - HALO)).all(axis=1)
        local.extend(xyz[near])
    return np.asarray(local)


def cells_and_sampler():
    raster_lo = LO - HALO
    raster = offshore_heights(ORIGIN, raster_lo, HI + HALO)
    nx, ny = HI - LO
    cropped = raster[HALO:HALO + ny + 1, HALO:HALO + nx + 1]
    eligible = np.isfinite(cropped) & (cropped <= 1.1)
    cells = eligible[:-1, :-1] & eligible[:-1, 1:] & eligible[1:, :-1] & eligible[1:, 1:]
    row, col = np.nonzero(cells)
    west, south = (ORIGIN + LO + np.column_stack((col, row))).T

    def sample(points):
        index = np.round(points - (ORIGIN + raster_lo), 7)
        cell = np.minimum(np.floor(index).astype(int), np.asarray(raster.shape[::-1]) - 2)
        i, j = cell.T
        u, v = (index - cell).T
        weights = np.stack(((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v))
        values = np.stack((raster[j, i], raster[j, i + 1], raster[j + 1, i], raster[j + 1, i + 1]))
        return (weights * np.where(weights > 0, values, 0)).sum(axis=0)

    return shapely.box(west, south, west + 1, south + 1), sample, int((~np.isfinite(cropped)).sum())


def trace_route(source_triangles, floor_triangles):
    east = np.asarray(ROUTE_EAST)
    line = shapely.LineString(np.column_stack((east, -139 + (east - 462) * ROUTE_GRID_RISE)))
    hits = []
    for label, triangles in (("existing", source_triangles), ("shelf", floor_triangles)):
        coverage = shapely.intersection(shapely.polygons(triangles[:, :, :2]), line)
        for index, section in enumerate(coverage):
            if section.geom_type != "LineString" or section.length < 1e-7:
                continue
            a, b, c = triangles[index]
            span = np.asarray((b - a, c - a))
            slope = np.linalg.solve(span[:, :2], span[:, 2])
            endpoints = sorted((float(site[0]), float(a[2] + (site - a[:2]) @ slope))
                               for site in np.asarray(section.coords))
            hits.append((*endpoints, label, float(np.linalg.norm(slope))))
    hits.sort()
    gap = max([hits[0][0][0] - east[0], east[1] - hits[-1][1][0]] +
              [b[0][0] - a[1][0] for a, b in pairwise(hits)])
    join = [(a[1], b[0]) for a, b in pairwise(hits) if a[2] != b[2]]
    step = max(abs(a[1][1] - b[0][1]) for a, b in pairwise(hits))
    if gap > 0.001 or step > 0.002 or not join:
        raise RuntimeError(f"Walk route has {gap:.4f} m gaps, {step:.4f} m steps or no mesh crossing")
    return {
        "east_span_m": ROUTE_EAST,
        "actual_route_length_m": round(float(line.length), 4),
        "maximum_easting_gap_m": round(float(gap), 6),
        "maximum_height_step_m": round(float(step), 6),
        "maximum_grade": round(max(item[3] for item in hits), 4),
        "crossings_east_and_height_m": join,
    }


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    source = existing_meshes()
    occupied = shapely.union_all(shapely.polygons(source[:, :, :2]), grid_size=0.001)
    incidence = Counter(edge(a, b) for triangle in source
                        for a, b in zip(triangle, np.roll(triangle, -1, axis=0)))
    # Exclude crop-created edges. Existing land and floor retain their original
    # geometry, so candidate seam elevations come from actual mesh edge planes.
    attach = shapely.box(*(ORIGIN + LO - 1), *(ORIGIN + HI + 1))
    boundary = np.asarray([pair for pair, count in incidence.items() if count == 1 and
                           shapely.intersects(shapely.linestrings(np.asarray(pair)[:, :2]), attach)])
    cells, sample, missing = cells_and_sampler()
    clipped = shapely.difference(cells, occupied, grid_size=0.001)
    polygons = [part for cell in clipped for part in shapely.get_parts(cell)
                if part.geom_type == "Polygon" and not part.is_empty]
    triangles = [part for polygon in polygons
                 for part in shapely.get_parts(shapely.constrained_delaunay_triangles(polygon))]
    xy_faces = [tuple(tuple(round(float(coord), 3) for coord in point)
                      for point in triangle.exterior.coords[:3]) for triangle in triangles]
    points = np.asarray(sorted({point for triangle in xy_faces for point in triangle}))
    lookup = {tuple(point): i for i, point in enumerate(points)}
    faces = np.asarray([[lookup[point] for point in triangle] for triangle in xy_faces])
    distances, boundary_heights = project_to_edges(points, boundary)
    offsets = boundary[:, :, 2] - sample(boundary[:, :, :2].reshape(-1, 2)).reshape(-1, 2)
    _, offset_at_projection = project_to_edges(points, np.dstack((boundary[:, :, :2], offsets)))
    nearest = distances.argmin(axis=1)
    distance = distances.min(axis=1)
    sample_rows = np.arange(len(points))
    pin = distance <= 0.001
    prescribed = boundary_heights[sample_rows, nearest]
    conflict = (distances <= 0.001) & (abs(boundary_heights - prescribed[:, None]) > 0.004)
    if conflict.any():
        raise RuntimeError("Existing meshes disagree on a shared shelf seam height")
    weights = np.exp(-(distances - distance[:, None]) / 0.85)
    correction = (weights * offset_at_projection).sum(axis=1) / weights.sum(axis=1)
    heights = sample(points) + correction * (1 - smoothstep(distance / 5))
    heights[pin] = prescribed[pin]
    heights = np.round(heights, 3)
    if not np.isfinite(heights).all() or not pin.any():
        raise RuntimeError("Shelf elevations or seam lack source support")
    xyz = np.column_stack((points, heights))
    a, b, c = xyz[faces].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    if (abs(normal[:, 2]) < 1e-8).any():
        raise RuntimeError("Degenerate shelf face")
    faces[normal[:, 2] < 0] = faces[normal[:, 2] < 0][:, [0, 2, 1]]
    grade = np.linalg.norm(normal[:, :2], axis=1) / abs(normal[:, 2])
    topology = Counter(edge(a, b) for triangle in xy_faces for a, b in zip(triangle, (*triangle[1:], triangle[0])))
    if max(topology.values()) > 2:
        raise RuntimeError("Nonmanifold shelf edge")
    area = abs(normal[:, 2]) / 2
    footprint = shapely.union_all(triangles)
    overlap = float(shapely.area(shapely.intersection(footprint, occupied)))
    if overlap > 0.0001:
        raise RuntimeError(f"Shelf overlaps existing ground: {overlap:.6f} m²")
    seam = shapely.intersection(footprint.boundary, occupied.boundary)
    audit = {
        "bathymetry_source": CUDEM.relative_to(ROOT).as_posix(),
        "bounds_east_north_m": [*(ORIGIN + LO), *(ORIGIN + HI)],
        "vertices": len(points), "faces": len(faces),
        "footprint_area_m2": round(float(area.sum()), 4),
        "positive_area_overlap_with_existing_ground_m2": overlap,
        "missing_cudem_nodes": missing,
        "matched_seam_vertices": int(pin.sum()),
        "shared_seam_length_m": round(float(shapely.length(seam)), 4),
        "maximum_seam_height_error_m": round(float(abs(heights[pin] - prescribed[pin]).max()), 5),
        "maximum_grade": round(float(grade.max()), 4),
        "area_above_50_percent_grade_m2": round(float(area[grade > 0.5].sum()), 4),
        "route": trace_route(source, xyz[faces]),
        "limitations": "Bounded CUDEM-supported shelf. The NOAA source datums are unaligned. Finite shelf ends do not promise safe offshore movement.",
    }
    OUTPUT.mkdir()
    with (OUTPUT / "e462_route_shelf.obj").open("x", encoding="ascii", newline="\n") as stream:
        stream.write("# E462 test-route shelf. Local east, north and height in meters.\n")
        for x, y, z in xyz:
            stream.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for a, b, c in faces + 1:
            stream.write(f"f {a} {b} {c}\n")
    report = json.dumps(audit, indent=2)
    (OUTPUT / "floor_audit.json").write_text(report + "\n", encoding="ascii")
    print(report)


if __name__ == "__main__":
    build()
