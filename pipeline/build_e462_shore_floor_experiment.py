"""Build a bounded shallow floor near the E462 screenshot using local CUDEM.

The restored grades are an artistic approximation between source terrain and
the offshore bed. CUDEM local MSL and NOAA 10335 NAVD88 are not aligned.
"""

from collections import Counter, defaultdict, deque
import json

import numpy as np
import shapely

from build_lanikai_shallow_floor_experiment import (
    CUDEM, DERIVED, ROOT, WATER_Z_M, coarse_seabed_heights, offshore_heights,
    read_mesh, smoothstep,
)


OUTPUT = DERIVED / "noaa_10335_e462_floor_experiment"
LAND = DERIVED / "noaa_10335_coast_detail_experiment_compact"
LAND_MESHES = ("coast_5m_cutout", "coast_1m_inset", "coast_1m_5m_connector")
# Match the shared 1 m grid phase of the existing 1 m and 5 m assets.
ORIGIN = np.array([0.1, -0.11])
LO = np.array([445, -165])
HI = np.array([520, -120])
MAX_WIDTH = 22.0
NEAR_SUPPORT_RADIUS = 2.5
OFFSHORE_LIMIT = -0.15
NEAR_LIMIT = 0.15


def edge(a, b):
    return tuple(sorted((tuple(a), tuple(b))))


def land_geometry():
    local = []
    for name in LAND_MESHES:
        vertices, faces = read_mesh(LAND / f"{name}.obj")
        triangles = vertices[faces]
        xy = triangles[:, :, :2]
        # Keep a halo so the crop cannot introduce fake exposed coast edges.
        nearby = ((xy.min(axis=1) <= ORIGIN + HI + 10) &
                  (xy.max(axis=1) >= ORIGIN + LO - 10)).all(axis=1)
        local.extend(triangles[nearby])
    local = np.asarray(local)
    land_triangles = shapely.polygons(local[:, :, :2])
    land = shapely.union_all(land_triangles, grid_size=0.001)
    counts = Counter(edge(a, b) for a, b, c in local
                     for a, b in ((a, b), (b, c), (c, a)))
    bounds = shapely.box(*(ORIGIN + LO - 1), *(ORIGIN + HI + 1))
    boundary = np.array([pair for pair, n in counts.items() if n == 1 and
                         shapely.intersects(shapely.linestrings(np.asarray(pair)[:, :2]), bounds)])
    if not len(boundary):
        raise RuntimeError("No existing coastal edges in trial window")
    return land, boundary


def project_to_edges(points, segments):
    """Return shortest distances and edge heights for the queried XY points."""
    start, end = segments[:, 0], segments[:, 1]
    span = end - start
    offset = points[:, None] - start[:, :2]
    t = np.clip(np.einsum("ijk,jk->ij", offset, span[:, :2]) /
                np.einsum("ij,ij->i", span[:, :2], span[:, :2]), 0, 1)
    distance = np.linalg.norm(offset - t[:, :, None] * span[:, :2], axis=2)
    return distance, start[:, 2] + t * span[:, 2]


def source_value(points, raster):
    """Bilinear sample a finite, 1 m CUDEM support grid at clipped vertices."""
    # At a cell boundary, adjacent missing data have zero weight. Account
    # for floating point coordinate error before choosing the support cell.
    index = np.round(points - (ORIGIN + LO), 7)
    cell = np.minimum(np.floor(index).astype(int), HI - LO - 1)
    i, j = cell.T
    u, v = (index - cell).T
    weights = np.stack(((1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v))
    values = np.stack((raster[j, i], raster[j, i + 1], raster[j + 1, i], raster[j + 1, i + 1]))
    return (weights * np.where(weights > 0, values, 0)).sum(axis=0)


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    land, boundary = land_geometry()
    low = boundary[(boundary[:, :, 2].min(axis=1) <= 1.3) &
                   (boundary[:, :, 2].max(axis=1) <= 2.1)]
    if not len(low):
        raise RuntimeError("No low coastal edges in trial window")
    raster = offshore_heights(ORIGIN, LO, HI)
    nx, ny = HI - LO
    east, north = np.meshgrid(np.arange(nx + 1), np.arange(ny + 1))
    nodes = ORIGIN + LO + np.stack((east, north), axis=-1)
    distance, _ = project_to_edges(nodes.reshape(-1, 2), low)
    distance = distance.min(axis=1).reshape(east.shape)
    supported = np.isfinite(raster) & ((raster < OFFSHORE_LIMIT) |
                ((raster <= NEAR_LIMIT) & (distance <= NEAR_SUPPORT_RADIUS)))
    eligible = supported & (distance <= MAX_WIDTH)
    filled_cells = np.logical_and.reduce([eligible[:-1, :-1], eligible[1:, :-1],
                                          eligible[:-1, 1:], eligible[1:, 1:]])
    j, i = np.where(filled_cells)
    west, south = (ORIGIN + LO + np.column_stack((i, j))).T
    cells = shapely.box(west, south, west + 1, south + 1)
    clipped = shapely.difference(cells, land, grid_size=0.001)

    boundary_segments = shapely.linestrings(boundary[:, :, :2])
    seam = shapely.intersection(land.boundary, shapely.union_all(boundary_segments))
    triangles = []
    for piece in clipped:
        for polygon in shapely.get_parts(piece):
            if polygon.geom_type != "Polygon" or polygon.is_empty:
                continue
            triangles.extend(shapely.get_parts(shapely.constrained_delaunay_triangles(polygon)))
    xy_faces = [tuple(tuple(round(float(x), 3) for x in p) for p in t.exterior.coords[:3])
                for t in triangles]

    edge_faces = defaultdict(list)
    for idx, (a, b, c) in enumerate(xy_faces):
        for a, b in ((a, b), (b, c), (c, a)):
            edge_faces[edge(a, b)].append(idx)
    seed_edges = [pair for pair, ids in edge_faces.items() if len(ids) == 1 and
                  shapely.distance(seam, shapely.Point(np.mean(pair, axis=0))) <= 0.001]
    attached = set(idx for pair in seed_edges for idx in edge_faces[pair])
    if not attached:
        raise RuntimeError("No trial faces touch existing terrain")
    pending = deque(attached)
    while pending:
        idx = pending.popleft()
        a, b, c = xy_faces[idx]
        for pair in (edge(a, b), edge(b, c), edge(c, a)):
            for other in edge_faces[pair]:
                if other not in attached:
                    attached.add(other)
                    pending.append(other)
    triangles = np.asarray([triangles[idx] for idx in sorted(attached)], dtype=object)
    faces = [xy_faces[idx] for idx in sorted(attached)]
    keys = sorted({p for face in faces for p in face})
    ids = {p: idx for idx, p in enumerate(keys)}
    points = np.asarray(keys)
    d, h = project_to_edges(points, low)
    nearest = d.min(axis=1)
    weights = np.exp(-(d - nearest[:, None]) / 1.25)
    shore = (weights * h).sum(axis=1) / weights.sum(axis=1)
    depth = source_value(points, raster)
    coarse = coarse_seabed_heights(points)
    offshore = np.where(np.isfinite(coarse), coarse - 0.04, depth)
    # Keep the source land elevations at the seam before progressively mixing
    # into the existing seabed or finite raw CUDEM farther offshore.
    approach = shore - 0.105 * nearest
    wet_limit = WATER_Z_M - 0.05
    cap = smoothstep((nearest - 3.0) / 5.0)
    approach -= cap * np.maximum(approach - wet_limit, 0)
    blend = smoothstep((nearest - 4.0) / 13.0)
    z = approach * (1 - blend) + offshore * blend

    bd, bz = project_to_edges(points, boundary)
    index = bd.argmin(axis=1)
    seam_vertices = bd.min(axis=1) <= 0.001
    prescribed = bz[np.arange(len(points)), index]
    conflicting = ((bd <= 0.001) & (abs(bz - prescribed[:, None]) > 0.004)).any(axis=1)
    if np.any(conflicting & seam_vertices):
        raise RuntimeError("Nearby existing land edges disagree in height")
    z[seam_vertices] = prescribed[seam_vertices]
    if not np.isfinite(z).all():
        raise RuntimeError("Unsupported vertex height")
    z = np.round(z, 3)

    topology = Counter(edge(a, b) for a, b, c in faces
                       for a, b in ((a, b), (b, c), (c, a)))
    if max(topology.values()) > 2:
        raise RuntimeError("Trial has a nonmanifold floor edge")
    shared = [pair for pair in seed_edges if pair in topology]
    for pair in shared:
        if not all(seam_vertices[ids[p]] for p in pair):
            raise RuntimeError("An attached floor edge failed its height readback")
    positive_overlap = float(shapely.area(shapely.intersection(shapely.union_all(triangles), land)))
    if positive_overlap > 0.0001:
        raise RuntimeError(f"Floor overlaps existing land: {positive_overlap:.6f} m²")
    xyz = np.column_stack((points, z))
    face_indices = np.array([[ids[p] for p in face] for face in faces])
    A, B, C = xyz[face_indices].transpose(1, 0, 2)
    normal = np.cross(B - A, C - A)
    if np.min(np.abs(normal[:, 2])) < 1e-8:
        raise RuntimeError("Zero-area floor face")
    grades = np.linalg.norm(normal[:, :2], axis=1) / np.abs(normal[:, 2])
    face_indices[normal[:, 2] < 0] = face_indices[normal[:, 2] < 0][:, [0, 2, 1]]
    area = np.abs(normal[:, 2]) / 2
    floor = shapely.union_all(triangles)
    checked = {}
    probes = {
        "near_corner": [(466.6, -137.8), (468, -137), (470, -137)],
        "black_wedge_ahead": [(496, -136), (498, -138), (500, -138), (501, -139),
                              (496, -142), (503, -135)],
    }
    for key, coords in probes.items():
        covered = shapely.covers(floor, shapely.points(coords))
        if not covered.all():
            raise RuntimeError(f"Floor misses {np.asarray(coords)[~covered].tolist()} in {key}")
        levels = np.round(source_value(np.asarray(coords), raster), 3)
        checked[key] = [{"east_north_m": point, "floor_covered": True, "cudem_m": float(level)}
                        for point, level in zip(coords, levels)]
    report = {
        "window_east_north_m": [*(ORIGIN + LO), *(ORIGIN + HI)],
        "bathymetry_source": CUDEM.relative_to(ROOT).as_posix(),
        "vertices": len(xyz), "faces": len(face_indices), "area_m2": round(float(area.sum()), 4),
        "candidate_support_grid_nodes": int(raster.size),
        "finite_cudem_grid_nodes": int(np.isfinite(raster).sum()),
        "missing_cudem_grid_nodes": int((~np.isfinite(raster)).sum()),
        "positive_or_near_datum_grid_nodes_excluded": int((np.isfinite(raster) & ~supported).sum()),
        "connected_faces_discarded": len(xy_faces) - len(faces),
        "shared_land_edge_segments": len(shared),
        "shared_land_length_m": round(sum(shapely.length(shapely.linestrings(pair)) for pair in shared), 4),
        "matched_land_vertices": int(seam_vertices.sum()),
        "maximum_land_attachment_height_error_m": round(float(abs(z[seam_vertices] - prescribed[seam_vertices]).max()), 5),
        "positive_area_overlap_with_existing_land_m2": positive_overlap,
        "nonmanifold_edges": 0,
        "maximum_face_grade": round(float(grades.max()), 4),
        "face_grade_p95": round(float(np.percentile(grades, 95)), 4),
        "area_face_grade_above_half_m2": round(float(area[grades > 0.5].sum()), 4),
        "probes": checked,
        "limitations": "Artistic fill between unaligned source datums. Land edges may be subdivided at the existing plane. "
                       "Clipped and bounded support. Validate water rendering and walking before adoption.",
    }
    OUTPUT.mkdir()
    with (OUTPUT / "e462_floor.obj").open("x", encoding="ascii", newline="\n") as output:
        output.write("# Provisional E462 shallow floor. Local east, north and height in meters.\n")
        for x, y, zz in xyz:
            output.write(f"v {x:.3f} {y:.3f} {zz:.3f}\n")
        for a, b, c in face_indices + 1:
            output.write(f"f {a} {b} {c}\n")
    audit = json.dumps(report, indent=2)
    (OUTPUT / "floor_audit.json").write_text(audit + "\n", encoding="ascii")
    print(audit)


if __name__ == "__main__":
    build()
