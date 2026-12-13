"""Regrade the exposed E462 sand shelf with its adjoining terrain.

This is a bounded artistic transition. It does not align the NOAA vertical
datums or claim a surveyed shoreline. The meshes keep their existing XY
footprints and the outer contact with the unmodified 5 m terrain and shelf.
"""

from collections import defaultdict
import json

import numpy as np
import shapely

from build_e462_gentle_floor_experiment import OUTPUT as GENTLE, grades, mesh_edges, relax
from build_e462_morning_floor_experiment import exposed_area
from build_e462_route_shelf_experiment import OUTPUT as SHELF
from build_e462_shore_floor_experiment import DERIVED, LAND, ROOT, WATER_Z_M, read_mesh, smoothstep


OUTPUT = DERIVED / "noaa_10335_e462_joined_shore_trial"
INPUTS = {
    "e462_floor": GENTLE / "e462_floor.obj",
    "coast_1m_inset": LAND / "coast_1m_inset.obj",
    "coast_1m_5m_connector": LAND / "coast_1m_5m_connector.obj",
    "coast_5m_cutout": LAND / "coast_5m_cutout.obj",
    "e462_route_shelf": SHELF / "e462_route_shelf.obj",
}
CHANGE = ("e462_floor", "coast_1m_inset", "coast_1m_5m_connector")
FLOOR, INSET, CONNECTOR = CHANGE
BOUNDS = (488, -151, 521, -118)
GRADE_LIMIT = 0.50
JOIN_TOLERANCE = 0.001


def touches_box(triangles, bounds):
    west, south, east, north = bounds
    return ((triangles.min(axis=1) <= [east, north]) &
            (triangles.max(axis=1) >= [west, south])).all(axis=1)


def boundary_edges(faces):
    return np.asarray([pair for pair, count in mesh_edges(faces).items() if count == 1])


def gather_meshes():
    sources = {}
    point_ids = {}
    heights = defaultdict(list)
    all_faces = []
    face_groups = []
    local_bounds = np.asarray(BOUNDS) + [-5, -5, 5, 5]
    for name, path in INPUTS.items():
        vertices, faces = read_mesh(path)
        nearby = faces[touches_box(vertices[faces, :2], local_bounds)]
        local_to_joined = np.full(len(vertices), -1, dtype=int)
        for i in np.unique(nearby):
            x, y, height = vertices[i]
            key = (float(x), float(y))
            local_to_joined[i] = point_ids.setdefault(key, len(point_ids))
            heights[local_to_joined[i]].append(height)
        joined_faces = local_to_joined[nearby]
        sources[name] = (vertices, faces, local_to_joined, boundary_edges(joined_faces))
        all_faces.extend(joined_faces)
        face_groups.extend([name] * len(joined_faces))
    if max(float(np.ptp(samples)) for samples in heights.values()) > JOIN_TOLERANCE + 1e-8:
        raise RuntimeError("Existing coincident terrain vertices differ in elevation")
    original = np.asarray([np.mean(heights[i]) for i in range(len(point_ids))])
    return sources, np.asarray(list(point_ids)), original, np.asarray(all_faces), np.asarray(face_groups)


def coastal_distance(xy):
    # Guide the temporary profile along the visible low edge exposed by the
    # geometry comparison. The polyline is only a blend guide.
    line = shapely.LineString([(495, -143), (501, -139), (503, -135), (505, -132),
                              (507, -128), (510, -123), (512, -119)])
    return shapely.distance(shapely.points(xy), line)


def prescribed_change(xy, original):
    x, y = xy.T
    west, south, east, north = BOUNDS
    weight = (smoothstep((x - west) / 8) * smoothstep((east - x) / 9)
              * smoothstep((y - south) / 8) * smoothstep((north - y) / 7))
    ceiling = WATER_Z_M - 0.37 + 0.135 * coastal_distance(xy)
    return -weight * np.clip(original - ceiling, 0.0, 1.10)


def t_contacts(xy, floor, other):
    """Find floor boundary vertices interpolated from adjoining long edges."""
    point_ids = np.unique(floor)
    segments = shapely.linestrings(xy[other])
    query = shapely.points(xy[point_ids])
    point_indices, edge_indices = shapely.STRtree(segments).query(
        query, predicate="dwithin", distance=0.0008
    )
    contacts = {}
    for i, j in zip(point_indices, edge_indices):
        point, (a, b) = point_ids[i], other[j]
        if point in (a, b):
            continue
        offset, length = xy[point] - xy[a], xy[b] - xy[a]
        fraction = float(offset @ length / (length @ length))
        if 1e-6 < fraction < 1 - 1e-6:
            contacts[int(point)] = (int(a), int(b), fraction)
    return contacts


def fit():
    sources, xy, original, faces, groups = gather_meshes()
    displacement = prescribed_change(xy, original)
    # Keep the coarse beach and downstream shelf as they were. Their matched
    # coastline nodes also fix the corresponding vertices of these meshes.
    fixed = displacement == 0
    for name in INPUTS.keys() - set(CHANGE):
        fixed[sources[name][2][sources[name][2] >= 0]] = True
    displacement[fixed] = 0.0
    # The 1 m floor ends partway along some original 5 m or connector edges.
    # Prescribe a linear correction along those shared straight segments.
    floor_edges = sources[FLOOR][3]
    contacts = t_contacts(xy, floor_edges, np.concatenate(
        [sources[name][3] for name in ("coast_5m_cutout", CONNECTOR)]
    ))
    for point, (a, b, fraction) in contacts.items():
        fixed[list((point, a, b))] = True
        displacement[point] = (1 - fraction) * displacement[a] + fraction * displacement[b]

    corners = xy[faces]
    operators = np.linalg.inv(corners[:, 1:] - corners[:, :1]) @ np.array([[-1, 1, 0], [-1, 0, 1]])
    areas = abs(np.linalg.det(corners[:, 1:] - corners[:, :1])) / 2
    fitted = relax(operators, faces, areas, original + displacement, fixed,
                   np.array(sorted(mesh_edges(faces))))
    correction = np.round(fitted - original, 3)
    correction[fixed] = np.round(displacement[fixed], 3)
    for point, (a, b, fraction) in contacts.items():
        correction[point] = np.round((1 - fraction) * correction[a] + fraction * correction[b], 3)
    before = grades(operators, faces, original)
    after = grades(operators, faces, original + correction)
    changed = (correction[faces] != 0).any(axis=1)
    grade_report = {}
    for name in CHANGE:
        mask = changed & (groups == name)
        if not mask.any():
            continue
        over = mask & (after > GRADE_LIMIT)
        grade_report[name] = {
            "changed_faces": int(mask.sum()),
            "maximum_grade_before": round(float(before[mask].max()), 4),
            "maximum_grade_after": round(float(after[mask].max()), 4),
            "area_above_50_percent_grade_m2": round(float(areas[over].sum()), 4),
            "area_newly_above_50_percent_grade_m2": round(float(areas[over & (before <= GRADE_LIMIT)].sum()), 4),
        }
    overlap_error = [abs(correction[p] - (1 - t) * correction[a] - t * correction[b])
                     for p, (a, b, t) in contacts.items()]
    if max(overlap_error, default=0) > 0.00051:
        raise RuntimeError("Excess interpolation error along the shared connector edge")
    # Review the raised shelf area in both the added floor and existing coast.
    roi = (494, -145, 512, -124)
    review = np.isin(groups, CHANGE) & touches_box(corners, roi)
    assembled = np.column_stack((xy, original + correction))
    previous = np.column_stack((xy, original))
    audit = {
        "inputs": {key: path.relative_to(ROOT).as_posix() for key, path in INPUTS.items()},
        "work_bounds_east_north_m": BOUNDS,
        "review_bounds_east_north_m": roi,
        "adjusted_vertices": int((correction != 0).sum()),
        "maximum_depth_increase_m": round(float(-correction.min()), 3),
        "maximum_height_increase_m": round(float(correction.max()), 3),
        "shared_segment_interpolations": len(contacts),
        "maximum_interpolated_seam_delta_error_m": round(max(overlap_error, default=0), 5),
        "grade": grade_report,
        "exposed_area_review_faces_m2": [
            {
                "water_height_m": height,
                "before": exposed_area(previous[faces[review]], height),
                "after": exposed_area(assembled[faces[review]], height),
            }
            for height in (WATER_Z_M - 0.04, WATER_Z_M, WATER_Z_M + 0.04)
        ],
        "limitations": "Artistic elevation transition. Requires rendered comparison and collision validation.",
    }
    return sources, correction, audit


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    sources, correction, audit = fit()
    grade = audit["grade"]
    if any(row["area_newly_above_50_percent_grade_m2"] > 0.001 for row in grade.values()):
        raise RuntimeError(f"Candidate introduced extra steep ground: {grade}")
    OUTPUT.mkdir()
    for name in CHANGE:
        vertices, faces, vertex_ids, _ = sources[name]
        adjusted = vertices.copy()
        present = vertex_ids >= 0
        adjusted[present, 2] += correction[vertex_ids[present]]
        with (OUTPUT / f"{name}.obj").open("x", encoding="ascii", newline="\n") as out:
            out.write("# Local E462 grading trial. East, north and height are in meters.\n")
            for x, y, z in adjusted:
                out.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
            for a, b, c in faces + 1:
                out.write(f"f {a} {b} {c}\n")
    result = json.dumps(audit, indent=2)
    (OUTPUT / "floor_audit.json").write_text(result + "\n", encoding="ascii")
    print(result)


if __name__ == "__main__":
    build()
