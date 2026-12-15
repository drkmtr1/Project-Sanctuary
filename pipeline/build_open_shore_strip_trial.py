"""Build a bounded part of an open shoreline gap on top of --coast-gaps.

The preview gap northeast of E760 is naturally open over a much longer extent.
This trial selects a supported strip between two submerged cross-sections.
It pins real land and retained-bed attachments and records the open ends.
The height profile remains provisional across unaligned source datums.
"""

import argparse
import json

import numpy as np
import shapely

from build_lanikai_route_bed_replacement import (
    MAX_GRADE, PRECISION_M, TOLERANCE_M, TRIAL_NAME, V46_SURFACES,
    audit_replacement_coverage, audit_retained_seam, boundary_segments, coast,
    face_normals, footprint_cells, mesh_arrays, project_land_profile,
    relax_interior_grades, sample_triangles, save_mesh, support_footprint,
)
from build_lanikai_shore_smooth_experiment import WATER_Z_M


SOURCE_DIR = coast.DERIVED / (TRIAL_NAME + '_coast_gaps')
SCAN_LO = np.array([715, -210])
SCAN_HI = np.array([830, -90])
DEFAULT_WEST, DEFAULT_EAST = 757.1, 786.1
PROBE = shapely.Point(760, -148)
BED_BLEND_RADIUS_M = 17.0
CAP_CLEARANCE_BELOW_PLANE_M = 0.05


def local_subset(triangles, lower, upper, halo=0):
    xy = triangles[:, :, :2]
    return ((xy.min(axis=1) <= upper + halo) & (xy.max(axis=1) >= lower - halo)).all(axis=1)


def assert_profile(rim, reference, candidate, name):
    samples = np.unique(shapely.get_coordinates(shapely.segmentize(rim, 0.125)), axis=0)
    if not len(samples):
        raise RuntimeError(f'No {name} perimeter samples')
    original = sample_triangles(reference, samples, tolerance=2 * PRECISION_M)
    revised = sample_triangles(candidate, samples, tolerance=2 * PRECISION_M)
    if not np.isfinite(np.column_stack((original, revised))).all():
        raise RuntimeError(f'Missing heights along the {name} perimeter')
    error = float(np.max(np.abs(original - revised)))
    if error > TOLERANCE_M:
        raise RuntimeError(f'{name} perimeter differs by {error:.4f} m')
    return {'length_m': rim.length, 'samples': len(samples), 'max_height_error_m': error}


def build(west, east, output):
    coast.LO, coast.HI = SCAN_LO, SCAN_HI
    lower, upper = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    corners, raster_height, missing_nodes = coast.supported_cells()
    support = support_footprint(corners, lower, upper)

    sources = [coast.DERIVED / relative for relative in V46_SURFACES.values()
               if coast.DERIVED / relative != coast.BED]
    ground = coast.local_faces(sources, 10)
    ground_footprint = shapely.union_all(shapely.polygons(ground[:, :, :2]), grid_size=PRECISION_M)
    previous_xyz, previous_faces = coast.read_mesh(SOURCE_DIR / 'lanikai_route_replacement.obj')
    previous = previous_xyz[previous_faces]
    previous_footprint = shapely.union_all(
        shapely.polygons(previous[local_subset(previous, lower, upper, 12), :, :2]),
        grid_size=PRECISION_M,
    )
    bed_xyz, bed_faces = coast.read_mesh(SOURCE_DIR / 'lanikai_retained_bed.obj')
    bed = bed_xyz[bed_faces]
    near = local_subset(bed, lower, upper, 12)
    bed_shapes = shapely.polygons(bed[near, :, :2])
    bed_footprint = shapely.union_all(bed_shapes, grid_size=PRECISION_M)
    occupied = shapely.union_all([ground_footprint, previous_footprint, bed_footprint], grid_size=PRECISION_M)
    components = shapely.difference(support, occupied, grid_size=PRECISION_M)
    source_gap, = (part for part in coast.polygonal(components) if part.covers(PROBE))
    band = shapely.box(west, lower[1], east, upper[1])
    clipped = shapely.intersection(source_gap, band, grid_size=PRECISION_M)
    gaps = [part for part in coast.polygonal(clipped) if part.covers(PROBE)]
    if len(gaps) != 1:
        raise RuntimeError('The easting range does not contain the E760 opening')
    gap = gaps[0]
    if gap.distance(support.boundary) <= TOLERANCE_M:
        raise RuntimeError('The selected strip touches the source eligibility boundary')

    cut = shapely.distance(bed_shapes, gap) <= BED_BLEND_RADIUS_M
    removed = shapely.union_all(bed_shapes[cut], grid_size=PRECISION_M)
    footprint = shapely.difference(shapely.union(gap, removed, grid_size=PRECISION_M),
                                   ground_footprint, grid_size=PRECISION_M)
    if max(footprint.difference(support).area, footprint.intersection(previous_footprint).area) > 1e-5:
        raise RuntimeError('Replacement extends beyond source support or into another replacement')
    retained = shapely.union_all(bed_shapes[~cut], grid_size=PRECISION_M)
    shoreline = shapely.intersection(gap.boundary, ground_footprint.boundary, grid_size=PRECISION_M)
    bed_rim = shapely.intersection(footprint.boundary, retained.boundary, grid_size=PRECISION_M)
    if min(shoreline.length, bed_rim.length) <= 1:
        raise RuntimeError('Missing land or seabed attachment')
    open_rim = shapely.difference(footprint.boundary, shapely.union_all([
        ground_footprint.boundary, retained.boundary,
    ], grid_size=PRECISION_M), grid_size=PRECISION_M)
    inherited_open = shapely.intersection(open_rim, bed_footprint.boundary, grid_size=PRECISION_M)
    caps = shapely.difference(open_rim, inherited_open, grid_size=PRECISION_M)
    if caps.difference(band.boundary.buffer(TOLERANCE_M)).length > TOLERANCE_M or caps.length < 1:
        raise RuntimeError('Unexpected open coastline boundary outside the two stated cross-sections')

    cells = footprint_cells(corners, footprint)
    tiles = shapely.intersection(cells[shapely.intersects(cells, footprint)], footprint, grid_size=PRECISION_M)
    points, faces = mesh_arrays(tiles)
    point_shapes = shapely.points(points)
    land_edges = boundary_segments(ground, ground_footprint)
    land_lines = shapely.linestrings(land_edges[:, :, :2])
    seam = land_edges[shapely.length(shapely.intersection(land_lines, shoreline, grid_size=PRECISION_M)) > TOLERANCE_M]
    old_bed_edges = boundary_segments(bed[near], bed_footprint)
    old_bed_lines = shapely.linestrings(old_bed_edges[:, :, :2])
    old_bed_edges = old_bed_edges[shapely.distance(old_bed_lines, gap) <= BED_BLEND_RADIUS_M + 14]
    if not len(seam) or not len(old_bed_edges):
        raise RuntimeError('Missing source profile edges')
    baseline = coast.make_bed_profile(bed[near], old_bed_edges, raster_height)
    original = baseline(points)[0]
    seam_base = baseline(seam[:, :, :2].reshape(-1, 2))[0].reshape(-1, 2)
    seam_delta = np.dstack((seam[:, :, :2], seam[:, :, 2] - seam_base))
    land_dist, land_z, adjustment = project_land_profile(points, seam, seam_delta)
    land_pin = shapely.distance(point_shapes, shoreline) <= 2 * PRECISION_M
    fixed_bed_rim = shapely.union(bed_rim, inherited_open, grid_size=PRECISION_M)
    bed_pin = shapely.distance(point_shapes, fixed_bed_rim) <= 2 * PRECISION_M
    if np.count_nonzero(land_pin) < 2 or np.count_nonzero(bed_pin) < 2 or np.any(land_pin & bed_pin):
        raise RuntimeError('Missing or incompatible attachment vertices')
    off_strip = np.maximum(np.maximum(west - points[:, 0], points[:, 0] - east), 0)
    bed_dist = shapely.distance(point_shapes, fixed_bed_rim)
    approach = coast.smoothstep(bed_dist / np.maximum(bed_dist + land_dist, 1e-6))
    z = original + adjustment * approach * (1 - coast.smoothstep(land_dist / 16)) * (1 - coast.smoothstep(off_strip / 12))
    z[land_pin] = land_z[land_pin]
    z[bed_pin] = original[bed_pin]
    if not np.isfinite(z).all():
        raise RuntimeError('Missing source-supported heights')
    fixed = shapely.distance(point_shapes, footprint.boundary) <= 2 * PRECISION_M
    z, relaxation = relax_interior_grades(points, z, faces, fixed | land_pin | bed_pin)
    xyz = np.column_stack((points, np.round(z, 6)))
    normals = face_normals(points, xyz[:, 2], faces)
    if np.any(np.abs(normals[:, 2]) < 1e-10):
        raise RuntimeError('Degenerate replacement face')
    grade = np.linalg.norm(normals[:, :2], axis=1) / np.abs(normals[:, 2])
    if grade.max() > MAX_GRADE:
        worst = xyz[faces[grade.argmax()]].tolist()
        raise RuntimeError(f'{np.count_nonzero(grade > MAX_GRADE)} over-grade faces. Peak {grade.max():.4f} at {worst}')
    faces[normals[:, 2] < 0] = faces[normals[:, 2] < 0][:, [0, 2, 1]]
    triangles = xyz[faces]
    polygons = shapely.polygons(triangles[:, :, :2])
    after = shapely.union_all(polygons, grid_size=PRECISION_M)
    geometry_errors = {
        'occupied_land_overlap_m2': after.intersection(ground_footprint).area,
        'retained_bed_overlap_m2': after.intersection(retained).area,
        'prior_replacement_overlap_m2': after.intersection(previous_footprint).area,
        'footprint_error_m2': after.symmetric_difference(footprint).area,
        'internal_overlap_m2': abs(shapely.area(polygons).sum() - after.area),
    }
    if max(geometry_errors.values()) > 1e-5:
        raise RuntimeError(f'Replacement fails geometry checks: {geometry_errors}')
    land_audit = assert_profile(shoreline, ground, triangles, 'land')
    bed_audit = audit_retained_seam(bed_rim, bed[near][~cut], triangles)
    inherited_audit = assert_profile(inherited_open, bed[near], triangles, 'inherited seabed edge')
    cap_points = np.unique(shapely.get_coordinates(shapely.segmentize(caps, 0.125)), axis=0)
    cap_z = sample_triangles(triangles, cap_points, tolerance=2 * PRECISION_M)
    cap_limit = WATER_Z_M - CAP_CLEARANCE_BELOW_PLANE_M
    if not np.isfinite(cap_z).all() or cap_z.max() > cap_limit:
        raise RuntimeError(f'Unattached end rises above the {cap_limit:.3f} m trial cap guard')

    updated = shapely.union_all([ground_footprint, previous_footprint, retained, after], grid_size=PRECISION_M)
    coverage = audit_replacement_coverage(support, occupied, updated, gap)
    global_cut = np.flatnonzero(near)[cut]
    retained_faces = np.ones(len(bed_faces), dtype=bool)
    retained_faces[global_cut] = False
    result = {
        'scan_bounds_east_north_m': [*lower, *upper],
        'strip_west_east_m': [west, east],
        'closed_surface_gain_m2': gap.area,
        'parent_gap_area_in_scan_m2': source_gap.area,
        'removed_bed_faces': len(global_cut),
        'replacement_faces': len(faces),
        'replacement_max_grade': float(grade.max()),
        'missing_source_nodes_in_scan': missing_nodes,
        'source_height_cutoff_m': coast.MAX_SOURCE_HEIGHT_M,
        'approx_water_plane_m': WATER_Z_M,
        'open_cap_length_m': caps.length,
        'open_cap_samples': len(cap_points),
        'max_open_cap_height_m': float(cap_z.max()),
        'land_perimeter': land_audit,
        'inherited_open_bed_perimeter': inherited_audit,
        **bed_audit,
        **geometry_errors,
        **relaxation,
        **coverage,
        'limitations': ('The larger gap stays open beyond both cut ends. The cap guard is based on '
                        'the approximate still water plane, not the minimum dynamic wave level. '
                        'Use with the prior coast-gap replacement mesh. Requires Unreal validation.'),
    }
    output.mkdir()
    save_mesh(output / 'strip_replacement.obj', xyz, faces)
    save_mesh(output / 'strip_retained_bed.obj', bed_xyz, bed_faces[retained_faces])
    with (output / 'audit.json').open('x', encoding='utf-8') as audit:
        json.dump(result, audit, indent=2)
        audit.write('\n')
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--west', type=float, default=DEFAULT_WEST)
    parser.add_argument('--east', type=float, default=DEFAULT_EAST)
    args = parser.parse_args()
    if not SCAN_LO[0] + 18 < args.west < PROBE.x < args.east < SCAN_HI[0] - 18:
        parser.error('Easting range must contain the source probe with enough seabed on either side')
    suffix = '_default' if (args.west, args.east) == (DEFAULT_WEST, DEFAULT_EAST) else f'_e{args.west:g}_e{args.east:g}'
    output = coast.DERIVED / ('noaa_e760_open_shore_strip_trial' + suffix)
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    build(round(args.west, 6), round(args.east, 6), output)


if __name__ == '__main__':
    main()
