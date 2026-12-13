"""Reduce excess dry shelf near E500 without moving the existing seams.

Morning viewport reprojection localizes the raised strip to the gentle
floor. Candidate depths blend toward finite local CUDEM values inside a
bounded window, while the existing land and installed trial seams are
fixed. The land datum and CUDEM datum are not aligned.
"""

import json

import numpy as np
import shapely

from build_e462_gentle_floor_experiment import (
    MAX_GRADE, OUTPUT as GENTLE, area_metrics, grades, mesh_edges, relax,
)
from build_e462_route_shelf_experiment import OUTPUT as SHELF
from build_e462_shore_floor_experiment import (
    CUDEM, DERIVED, HI, LO, ORIGIN, ROOT, WATER_Z_M,
    land_geometry, offshore_heights, project_to_edges, read_mesh, smoothstep, source_value,
)


OUTPUT = DERIVED / "noaa_10335_e462_morning_floor_experiment"
# These are across the whole adjustment, including the taper from the
# observed dark band at approximately E499–507 and N−141…−126.
WORK_BOUNDS = (491.5, -148, 517, -120)
REVIEW_BOUNDS = (494, -145, 512, -124)
TARGET_MINIMUM_M = WATER_Z_M - 1.175


def exposed_area(faces, height):
    """Clip each planar face at the chosen still-water elevation."""
    area = 0.0
    for face in faces[faces[:, :, 2].max(axis=1) > height]:
        corners = []
        for a, b in zip(face, np.roll(face, -1, axis=0)):
            if a[2] > height:
                corners.append(a[:2])
            if (a[2] > height) != (b[2] > height):
                corners.append((a + (b - a) * (height - a[2]) / (b[2] - a[2]))[:2])
        if len(corners) >= 3:
            area += shapely.Polygon(corners).area
    return round(float(area), 5)


def build():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite trial outputs: {OUTPUT}")
    source = GENTLE / "e462_floor.obj"
    vertices, faces = read_mesh(source)
    xy, original = vertices[:, :2], vertices[:, 2]
    corners = xy[faces]
    span = corners[:, 1:] - corners[:, :1]
    areas = np.linalg.det(span) / 2
    if (areas <= 0).any():
        raise RuntimeError("Unexpected face orientation or degenerate source mesh")
    operators = np.linalg.inv(span) @ np.array([[-1, 1, 0], [-1, 0, 1]])
    incidence = mesh_edges(faces)
    if max(incidence.values()) > 2:
        raise RuntimeError("Nonmanifold source floor")
    perimeter = np.zeros(len(vertices), dtype=bool)
    perimeter[list({i for edge, count in incidence.items() if count == 1 for i in edge})] = True
    land, boundary = land_geometry()
    land_distance, land_height = project_to_edges(xy, boundary)
    land_match = land_distance.min(axis=1) <= 0.001
    shelf_vertices, shelf_faces = read_mesh(SHELF / "e462_route_shelf.obj")
    shelf = shapely.union_all(shapely.polygons(shelf_vertices[shelf_faces, :2]))
    shelf_match = shapely.dwithin(shelf.boundary, shapely.points(xy), 0.001)
    x, y = xy.T
    west, south, east, north = WORK_BOUNDS
    weight = (smoothstep((x - west) / 5) * smoothstep((east - x) / 7)
              * smoothstep((y - south) / 4) * smoothstep((north - y) / 4))
    fixed = perimeter | land_match | shelf_match | (weight <= 0)
    support = source_value(xy, offshore_heights(ORIGIN, LO, HI))
    if not np.isfinite(support[~fixed]).all():
        raise RuntimeError("Missing CUDEM height in the morning floor adjustment")
    reference = original.copy()
    target = np.maximum(support[~fixed], TARGET_MINIMUM_M)
    reference[~fixed] -= weight[~fixed] * np.maximum(original[~fixed] - target, 0)
    adjusted = relax(operators, faces, areas, reference, fixed, np.array(sorted(incidence)))
    if not np.array_equal(adjusted[fixed], original[fixed]):
        raise RuntimeError("Trial changed a pinned boundary vertex")
    after = area_metrics(grades(operators, faces, adjusted), areas)
    if after["maximum_grade"] > MAX_GRADE:
        raise RuntimeError("Morning floor target exceeds the 50% grade cap")

    assembled = np.column_stack((xy, adjusted))
    footprint = shapely.union_all(shapely.polygons(corners))
    overlap = float(footprint.intersection(land).area)
    if overlap > 0.0001:
        raise RuntimeError("Trial overlaps existing land")
    west, south, east, north = REVIEW_BOUNDS
    review_nodes = (x >= west) & (x <= east) & (y >= south) & (y <= north)
    review = review_nodes[faces].any(axis=1)
    compare = [
        {
            "water_height_m": height,
            "original_m2": exposed_area(vertices[faces[review]], height),
            "adjusted_m2": exposed_area(assembled[faces[review]], height),
        }
        for height in (WATER_Z_M - 0.04, WATER_Z_M, WATER_Z_M + 0.04)
    ]
    if compare[1]["adjusted_m2"] >= compare[1]["original_m2"]:
        raise RuntimeError("Morning adjustment did not reduce exposed sand at still water")
    seam_error = abs(adjusted - land_height[np.arange(len(xy)), land_distance.argmin(axis=1)])
    change = adjusted - original
    audit = {
        "original_mesh": source.relative_to(ROOT).as_posix(),
        "bathymetry_source": CUDEM.relative_to(ROOT).as_posix(),
        "work_bounds_east_north_m": WORK_BOUNDS,
        "review_bounds_east_north_m": REVIEW_BOUNDS,
        "vertices": len(vertices), "faces": len(faces),
        "unchanged_footprint_m2": round(float(areas.sum()), 4),
        "land_overlap_m2": overlap,
        "pinned_land_vertices": int(land_match.sum()),
        "pinned_shelf_vertices": int(shelf_match.sum()),
        "pinned_perimeter_vertices": int(perimeter.sum()),
        "maximum_land_seam_error_m": round(float(seam_error[land_match].max()), 5),
        "maximum_depth_increase_m": round(float(-change.min()), 3),
        "maximum_height_increase_m": round(float(change.max()), 3),
        "grade": after,
        "exposed_area_in_faces_touching_review_window": compare,
        "limitations": "Still-water area is a numerical proxy. Compare daylight and morning screenshots, moving water, and collisions in Unreal before adopting.",
    }
    OUTPUT.mkdir()
    with (OUTPUT / "e462_floor.obj").open("x", encoding="ascii", newline="\n") as out:
        out.write("# E462 morning grade trial. Local east, north and height in meters.\n")
        for x, y, z in assembled:
            out.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")
        for a, b, c in faces + 1:
            out.write(f"f {a} {b} {c}\n")
    result = json.dumps(audit, indent=2)
    (OUTPUT / "floor_audit.json").write_text(result + "\n", encoding="ascii")
    print(result)


if __name__ == "__main__":
    build()
