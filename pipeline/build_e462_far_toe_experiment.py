"""Close a bounded gap in front of the 1 m coast inset seen from E462.

The NOAA land mesh and the CUDEM source use different vertical datums.
This trial pins the existing terrain edges, then tapers an artistic seam
correction into the sampled CUDEM bed.
"""

from collections import Counter
import json

import numpy as np
import shapely

from build_e462_gentle_floor_experiment import OUTPUT as GENTLE
from build_e462_route_shelf_experiment import OUTPUT as SHELF
from build_e462_shore_floor_experiment import (
    CUDEM, DERIVED, LAND, LAND_MESHES, ORIGIN, ROOT, WATER_Z_M, edge,
    offshore_heights, project_to_edges, read_mesh, smoothstep,
)


OUTPUT = DERIVED / "noaa_10335_e462_far_toe_experiment"
LO = np.array([532, -172])
HI = np.array([620, -123])
HALO = 4
MAX_WIDTH_M = 20.0
BLEND_WIDTH_M = 7.0
MAX_SOURCE_HEIGHT_M = 1.1


def load_terrain():
    paths = [LAND / f"{name}.obj" for name in LAND_MESHES]
    paths += [SHELF / "e462_route_shelf.obj", GENTLE / "e462_floor.obj",
              DERIVED / "noaa_10335_lanikai_cutout_experiment/aoi_10m.obj",
              DERIVED / "noaa_cudem_9428/shore_gap_waterguided_trial.obj"]
    parts = []
    for path in paths:
        vertices, faces = read_mesh(path)
        xyz = vertices[faces]
        xy = xyz[:, :, :2]
        within = ((xy.min(axis=1) <= ORIGIN + HI + HALO) &
                  (xy.max(axis=1) >= ORIGIN + LO - HALO)).all(axis=1)
        parts.append(xyz[within])
    return np.concatenate(parts)


def cudem_patch():
    origin = ORIGIN + LO - HALO
    raster = offshore_heights(ORIGIN, LO - HALO, HI + HALO)
    n, m = HI - LO
    grid = raster[HALO:HALO + m + 1, HALO:HALO + n + 1]
    support = np.isfinite(grid) & (grid <= MAX_SOURCE_HEIGHT_M)
    valid = support[:-1, :-1] & support[:-1, 1:] & support[1:, :-1] & support[1:, 1:]
    row, col = np.nonzero(valid)
    lower = ORIGIN + LO + np.column_stack((col, row))

    def sample(points):
        index = np.round(points - origin, 7)
        cell = np.floor(index).astype(int)
        x, y = cell.T
        u, v = (index - cell).T
        weights = np.stack(((1-u)*(1-v), u*(1-v), (1-u)*v, u*v))
        corners = np.stack((raster[y, x], raster[y, x+1],
                            raster[y+1, x], raster[y+1, x+1]))
        return (weights * np.where(weights > 0, corners, 0)).sum(axis=0)

    return lower, sample, int(np.count_nonzero(~np.isfinite(grid)))


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    source = load_terrain()
    occupied = shapely.union_all(shapely.polygons(source[:, :, :2]), grid_size=0.001)
    counts = Counter(edge(a, b) for triangle in source
                     for a, b in zip(triangle, np.roll(triangle, -1, axis=0)))
    attach = shapely.box(*(ORIGIN + LO - 1), *(ORIGIN + HI + 1))
    seam = np.asarray([pair for pair, count in counts.items() if count == 1
                       and shapely.intersects(shapely.linestrings(np.asarray(pair)[:, :2]), attach)
                       and shapely.distance(occupied.boundary, shapely.Point(np.mean(pair, axis=0)[:2])) <= 0.001])
    lower, sample, missing_samples = cudem_patch()
    nearby, _ = project_to_edges(lower + 0.5, seam)
    west, south = lower[nearby.min(axis=1) <= MAX_WIDTH_M].T
    cells = shapely.box(west, south, west + 1, south + 1)
    clipped = shapely.difference(cells, occupied, grid_size=0.001)
    pieces = [part for cell in clipped for part in shapely.get_parts(cell)
              if part.geom_type == "Polygon" and not part.is_empty]
    triangles = [tri for piece in pieces
                 for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(piece))]
    footprint = shapely.union_all(triangles)
    if any(shapely.length(shapely.intersection(part.boundary, occupied.boundary)) < 0.01
           for part in shapely.get_parts(footprint)):
        raise RuntimeError("Detached trial floor piece")
    xy_faces = [tuple(tuple(round(c, 3) for c in p) for p in tri.exterior.coords[:3])
                for tri in triangles]
    points = np.asarray(sorted({point for tri in xy_faces for point in tri}))
    ids = {tuple(point): i for i, point in enumerate(points)}
    faces = np.asarray([[ids[p] for p in tri] for tri in xy_faces])
    distances, edge_heights = project_to_edges(points, seam)
    nearest = distances.argmin(axis=1)
    row = np.arange(len(points))
    near_dist = distances[row, nearest]
    pinned = near_dist <= 0.001
    prescribed = edge_heights[row, nearest]
    if np.any((distances <= 0.001) & (abs(edge_heights - prescribed[:, None]) > 0.004)):
        raise RuntimeError("Conflicting elevations along the existing terrain seam")
    seam_source = sample(seam[:, :, :2].reshape(-1, 2)).reshape(-1, 2)
    offsets = seam[:, :, 2] - seam_source
    _, projected_offsets = project_to_edges(points, np.dstack((seam[:, :, :2], offsets)))
    weights = np.exp(-(distances - near_dist[:, None]) / 1.0)
    offset = (weights * projected_offsets).sum(axis=1) / weights.sum(axis=1)
    heights = sample(points) + offset * (1 - smoothstep(near_dist / BLEND_WIDTH_M))
    heights[pinned] = prescribed[pinned]
    if not np.isfinite(heights).all() or not pinned.any():
        raise RuntimeError("Missing elevation support at the trial floor")
    xyz = np.column_stack((points, np.round(heights, 3)))
    a, b, c = xyz[faces].transpose(1, 0, 2)
    normal = np.cross(b-a, c-a)
    areas = abs(normal[:, 2]) / 2
    if (areas < 1e-8).any():
        raise RuntimeError("Degenerate trial face")
    faces[normal[:, 2] < 0] = faces[normal[:, 2] < 0][:, [0, 2, 1]]
    grade = np.linalg.norm(normal[:, :2], axis=1) / abs(normal[:, 2])
    overlap = float(shapely.intersection(footprint, occupied).area)
    if overlap > 0.0001:
        raise RuntimeError(f"Trial overlaps {overlap:.6f} m² of existing ground")
    audit = {
        "bathymetry_source": CUDEM.relative_to(ROOT).as_posix(),
        "bounds_east_north_m": [*(ORIGIN + LO), *(ORIGIN + HI)],
        "vertices": len(points), "faces": len(faces),
        "footprint_area_m2": round(float(areas.sum()), 4),
        "area_with_any_vertex_above_water_m2": round(float(areas[(xyz[faces, 2] > WATER_Z_M).any(axis=1)].sum()), 4),
        "positive_area_overlap_with_existing_ground_m2": overlap,
        "missing_cudem_nodes": missing_samples,
        "matched_seam_vertices": int(pinned.sum()),
        "shared_seam_length_m": round(float(shapely.intersection(footprint.boundary, occupied.boundary).length), 4),
        "maximum_seam_height_error_m": round(float(abs(xyz[pinned, 2]-prescribed[pinned]).max()), 5),
        "maximum_grade": round(float(grade.max()), 4),
        "area_above_50_percent_grade_m2": round(float(areas[grade > 0.5].sum()), 4),
        "limitations": "Trial for screenshot comparison only. Unaligned NOAA source datums. The submerged mesh does not promise safe movement past its bounded ends.",
    }
    OUTPUT.mkdir()
    with (OUTPUT / "e462_far_toe.obj").open("x", encoding="ascii", newline="\n") as stream:
        stream.write("# E462 far toe. Local east, north and height in meters.\n")
        for x, y, z in xyz:
            stream.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for a, b, c in faces + 1:
            stream.write(f"f {a} {b} {c}\n")
    result = json.dumps(audit, indent=2)
    (OUTPUT / "floor_audit.json").write_text(result + "\n", encoding="ascii")
    print(result)


if __name__ == "__main__":
    build()
