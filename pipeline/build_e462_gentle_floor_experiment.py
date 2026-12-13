"""Relax steep facets of the E462 trial without moving its footprint or seams."""

from collections import Counter
import json

import numpy as np
import shapely

from build_e462_shore_floor_experiment import (
    DERIVED, OUTPUT as SOURCE, ROOT, WATER_Z_M, land_geometry, project_to_edges,
    read_mesh,
)


OUTPUT = DERIVED / "noaa_10335_e462_floor_gentle_experiment"
TARGET_GRADE = 0.29
MAX_GRADE = 0.50
HEIGHT_PENALTY = 0.01
SMOOTHNESS_PENALTY = 0.01


def mesh_edges(faces):
    return Counter(tuple(sorted(pair)) for face in faces
                   for pair in zip(face, np.roll(face, -1)))


def grades(operators, faces, heights):
    return np.linalg.norm(np.einsum("fij,fj->fi", operators, heights[faces]), axis=1)


def relax(operators, faces, areas, reference, fixed, edges):
    """Reduce excess grades with a penalty on departure from the first trial.

    Minimize squared grade excess, squared height changes and differences
    between neighboring height changes. A diagonal bound on curvature keeps
    the descent stable, including in narrow triangles along the existing seam.
    """
    heights = reference.copy()
    count = len(heights)
    indices = faces.ravel()
    triangle_weights = np.maximum(areas, 0.2)
    free = np.where(fixed[faces][:, None, :], 0, operators)
    free_count = (~fixed[faces]).sum(axis=1)
    curvature = free_count[:, None] * np.square(free).sum(axis=1) * triangle_weights[:, None]
    slope_curvature = np.bincount(indices, weights=curvature.ravel(), minlength=count)
    degree = np.bincount(edges.ravel(), minlength=count)
    step = 1 / (slope_curvature + HEIGHT_PENALTY + 2 * SMOOTHNESS_PENALTY * degree)
    start, end = edges.T

    for _ in range(1200):
        displacement = heights - reference
        slope = np.einsum("fij,fj->fi", operators, heights[faces])
        length = np.linalg.norm(slope, axis=1)
        excess = np.maximum(length - TARGET_GRADE, 0) / np.maximum(length, 1e-9)
        facet_derivative = np.einsum("fij,fi->fj", free, slope) * (excess * triangle_weights)[:, None]
        slope_derivative = np.bincount(indices, weights=facet_derivative.ravel(), minlength=count)
        link_derivative = SMOOTHNESS_PENALTY * (displacement[start] - displacement[end])
        smoothness_derivative = (np.bincount(start, weights=link_derivative, minlength=count) -
                                 np.bincount(end, weights=link_derivative, minlength=count))
        update = step * (slope_derivative + smoothness_derivative + HEIGHT_PENALTY * displacement)
        heights[~fixed] -= update[~fixed]
        if np.max(abs(update[~fixed])) < 1e-7:
            break
    return np.round(heights, 3)


def area_metrics(slope, areas):
    return {
        "maximum_grade": round(float(slope.max()), 4),
        "grade_p95": round(float(np.percentile(slope, 95)), 4),
        "area_above_50_percent_grade_m2": round(float(areas[slope > MAX_GRADE].sum()), 4),
    }


def probe_levels(probes, triangles, xy, faces, operators, before, after):
    checked = {}
    for key, locations in probes.items():
        checked[key] = []
        for location in locations:
            point = np.asarray(location["east_north_m"])
            hits = np.flatnonzero(shapely.covers(triangles, shapely.Point(point)))
            if not len(hits):
                raise RuntimeError(f"Floor misses target probe at {point.tolist()}")
            i = hits[0]
            corner = point - xy[faces[i, 0]]
            weights = np.array([1, 0, 0]) + corner @ operators[i]
            checked[key].append({
                **location,
                "first_trial_floor_m": round(float(weights @ before[faces[i]]), 3),
                "gentler_trial_floor_m": round(float(weights @ after[faces[i]]), 3),
            })
    return checked


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    source = SOURCE / "e462_floor.obj"
    reference, faces = read_mesh(source)
    primary = json.loads((SOURCE / "floor_audit.json").read_text(encoding="ascii"))
    xy, heights = reference[:, :2], reference[:, 2]
    corners = xy[faces]
    span = corners[:, 1:] - corners[:, :1]
    areas = np.linalg.det(span) / 2
    if np.any(areas <= 0):
        raise RuntimeError("The first trial has a zero-area or inverted face")
    operators = np.linalg.inv(span) @ np.array([[-1, 1, 0], [-1, 0, 1]])
    incidence = mesh_edges(faces)
    if max(incidence.values()) > 2:
        raise RuntimeError("The first trial has a nonmanifold edge")
    perimeter = np.array(sorted({i for pair, count in incidence.items() if count == 1 for i in pair}))
    land, boundary = land_geometry()
    distance, prescribed = project_to_edges(xy, boundary)
    nearest = distance.argmin(axis=1)
    seam = distance.min(axis=1) <= 0.001
    if seam.sum() != primary["matched_land_vertices"]:
        raise RuntimeError("Existing seam coverage no longer matches the first trial")
    fixed = seam.copy()
    fixed[perimeter] = True
    gentler = relax(operators, faces, areas, heights, fixed, np.array(sorted(incidence)))
    if not np.isfinite(gentler).all() or not np.array_equal(heights[fixed], gentler[fixed]):
        raise RuntimeError("Nonfinite elevation or moved trial boundary")
    seam_error = np.max(abs(gentler[seam] - prescribed[np.arange(len(xy)), nearest][seam]))
    if seam_error > 0.00051:
        raise RuntimeError(f"Candidate no longer matches the land seam: {seam_error} m")

    triangles = shapely.polygons(corners)
    land_overlap = float(shapely.area(shapely.intersection(shapely.union_all(triangles), land)))
    if land_overlap > 0.0001:
        raise RuntimeError(f"Floor overlaps existing land: {land_overlap:.6f} m²")
    before = area_metrics(grades(operators, faces, heights), areas)
    after = area_metrics(grades(operators, faces, gentler), areas)
    if after["maximum_grade"] > MAX_GRADE:
        raise RuntimeError(f"Candidate still exceeds 50% grade: {after['maximum_grade']}")
    displacement = gentler - heights
    report = {
        "first_trial_obj": source.relative_to(ROOT).as_posix(),
        "vertices": len(reference),
        "faces": len(faces),
        "footprint_area_m2": round(float(areas.sum()), 4),
        "added_footprint_area_m2": 0.0,
        "positive_area_overlap_with_existing_land_m2": land_overlap,
        "matched_land_vertices": int(seam.sum()),
        "shared_land_length_m": primary["shared_land_length_m"],
        "maximum_land_attachment_height_error_m": round(float(seam_error), 5),
        "fixed_land_and_perimeter_vertices": int(fixed.sum()),
        "missing_cudem_grid_nodes_in_first_trial": primary["missing_cudem_grid_nodes"],
        "slope_first_trial": before,
        "slope_gentler_trial": after,
        "maximum_height_reduction_m": round(float(-displacement.min()), 3),
        "maximum_height_increase_m": round(float(displacement.max()), 3),
        "vertices_moved_over_0_10_m": int((abs(displacement) > 0.1).sum()),
        "vertices_changed_from_wet_to_dry_at_still_water": int(((heights < WATER_Z_M) & (gentler >= WATER_Z_M)).sum()),
        "vertices_changed_from_dry_to_wet_at_still_water": int(((heights >= WATER_Z_M) & (gentler < WATER_Z_M)).sum()),
        "probes": probe_levels(primary["probes"], triangles, xy, faces, operators, heights, gentler),
        "limitations": "Provisional grades between unaligned source datums. Evaluate wave contact and walking in Unreal.",
    }
    OUTPUT.mkdir()
    with (OUTPUT / "e462_floor.obj").open("x", encoding="ascii", newline="\n") as output:
        output.write("# Gentler E462 shallow floor. Local east, north and height in meters.\n")
        for (x, y), height in zip(xy, gentler):
            output.write(f"v {x:.3f} {y:.3f} {height:.3f}\n")
        for a, b, c in faces + 1:
            output.write(f"f {a} {b} {c}\n")
    audit = json.dumps(report, indent=2)
    (OUTPUT / "floor_audit.json").write_text(audit + "\n", encoding="ascii")
    print(audit)


if __name__ == "__main__":
    build()
