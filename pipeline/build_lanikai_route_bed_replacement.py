"""Replace the shallow bed at source-supported Lanikai openings.

The filled gap and reshaped part of the bed form one rendered and colliding
surface. Complete coarse faces are removed from the original bed and the
retained faces stay on their original planes. The new grade is artistic.
"""

import argparse
from collections import Counter
import json

import numpy as np
import shapely

import build_e462_far_toe_collision_experiment as coast
from build_v44_shoreline_gate import SOURCES as V44_SURFACES


TRIAL_NAME = 'noaa_lanikai_route_bed_replacement_trial'
LAND = [coast.DERIVED / source for source in (
    'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj',
    'noaa_10335_lanikai_experiment/lanikai_stitch.obj',
    'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj',
    'noaa_10335_lanikai_cutout_experiment/aoi_10m.obj',
    'noaa_10335_coast_detail_experiment_compact/coast_5m_cutout.obj',
)]
BOUNDS = ([1140, -409], [1210, -337])
SEAM_BLEND_BOUNDS = ([1120, -435], [1240, -305])
MULTI_GAP_BOUNDS = ([1090, -465], [1270, -305])
EXPANDED_GAP_BOUNDS = ([900, -650], [1400, -200])
COAST_GAP_BOUNDS = ([-300, -1050], [1800, 550])
V46_SURFACES = V44_SURFACES | {
    'SM_Shore_1m_Provisional': 'noaa_10335_e121_joined_shallow_trial/shore_1m.obj',
    'Shallow waterguided trial': 'noaa_10335_e121_joined_shallow_trial/shore_gap_waterguided_trial.obj',
    'SM_Lanikai_1m_Provisional': 'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj',
    'SM_Lanikai_Stitch_Provisional': 'noaa_10335_lanikai_experiment/lanikai_stitch.obj',
    'SM_Lanikai_Corner_Provisional': 'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj',
    'Mokulua CUDEM - provisional MSL datum': 'noaa_cudem_9428/mokulua_land.obj',
}
GAP_SEED = (1173.23, -373.0)
PRECISION_M = 0.000001
TOLERANCE_M = 0.002
BLEND_RADIUS_M = 16.0
SHORE_PIN_RADIUS_M = 14.0
SHORE_FEATHER_M = 16.0
MIN_GAP_AREA_M2 = 0.5
MIN_CONTACT_M = 0.25
MAX_GRADE = 0.5


def sample_triangles(triangles, points, tolerance=0.0):
    projection = shapely.polygons(triangles[:, :, :2])
    tree = shapely.STRtree(projection)
    samples = shapely.points(points)
    if tolerance:
        point_id, face_id = tree.query(samples, predicate='dwithin', distance=tolerance)
    else:
        point_id, face_id = tree.query(samples, predicate='covered_by')
    slopes = np.linalg.solve(triangles[:, 1:, :2] - triangles[:, :1, :2],
                             (triangles[:, 1:, 2] - triangles[:, :1, 2])[..., None])[..., 0]
    heights = triangles[face_id, 0, 2] + np.einsum(
        'ij,ij->i', points[point_id] - triangles[face_id, 0, :2], slopes[face_id])
    result = np.full(len(points), -np.inf)
    np.maximum.at(result, point_id, heights)
    return result


def land_overlap_audit(replacement, land):
    """Compare both planes at every vertex of each XY intersection polygon."""
    replacement_shapes = shapely.polygons(replacement[:, :, :2])
    land_shapes = shapely.polygons(land[:, :, :2])
    tree = shapely.STRtree(land_shapes)
    replacement_idx, land_idx = tree.query(replacement_shapes, predicate='intersects')
    intersections = shapely.intersection(replacement_shapes[replacement_idx], land_shapes[land_idx])

    def plane_height(triangle, xy):
        gradient = np.linalg.solve(triangle[1:, :2] - triangle[0, :2], triangle[1:, 2] - triangle[0, 2])
        return triangle[0, 2] + (xy - triangle[0, :2]) @ gradient

    max_protrusion = 0.0
    near_coplanar_area = 0.0
    for a, b, polygon in zip(replacement_idx, land_idx, intersections):
        if polygon.area <= 1e-8:
            continue
        xy = shapely.get_coordinates(polygon)
        delta = plane_height(replacement[a], xy) - plane_height(land[b], xy)
        max_protrusion = max(max_protrusion, float(delta.max()))
        if np.abs(delta).max() <= TOLERANCE_M:
            near_coplanar_area += polygon.area
    return max_protrusion, near_coplanar_area


def audit_land_seam(footprint, land_footprint, ground, replacement, baseline, gap):
    """Sample the rendered profiles along the whole clipped shoreline."""
    rim = shapely.intersection(footprint.boundary, land_footprint.boundary, grid_size=PRECISION_M)
    xy = np.unique(shapely.get_coordinates(shapely.segmentize(rim, 0.25)), axis=0)
    land_z = sample_triangles(ground, xy, tolerance=2 * PRECISION_M)
    replacement_z = sample_triangles(replacement, xy, tolerance=2 * PRECISION_M)
    start_z = baseline(xy)[0]
    if not np.isfinite(np.column_stack((land_z, replacement_z, start_z))).all():
        raise RuntimeError('Missing terrain samples along clipped shoreline')
    near_gap = shapely.distance(shapely.points(xy), gap)
    pinned = near_gap <= SHORE_PIN_RADIUS_M
    error = np.abs(land_z - replacement_z)
    if not pinned.any() or error[pinned].max() > TOLERANCE_M:
        worst = np.flatnonzero(pinned)[np.argmax(error[pinned])] if pinned.any() else None
        raise RuntimeError(f'Clipped shoreline pin samples exceed tolerance at {xy[worst]}')
    return {
        'land_rim_length_m': rim.length,
        'land_rim_samples': len(xy),
        'pinned_land_rim_samples': int(pinned.sum()),
        'max_pinned_land_rim_error_m': float(error[pinned].max()),
        'max_pinned_land_rim_source_step_m': float(np.abs(land_z[pinned] - start_z[pinned]).max()),
        'max_unpinned_land_rim_error_m': float(error[~pinned].max()) if (~pinned).any() else None,
        'max_unpinned_land_rim_source_step_m': float(np.abs(land_z[~pinned] - start_z[~pinned]).max()) if (~pinned).any() else None,
    }


def boundary_segments(triangles, footprint):
    edges = Counter(coast.edge(a, b) for face in triangles
                    for a, b in zip(face, np.roll(face, -1, axis=0)))
    segments = np.asarray([pair for pair, count in edges.items() if count == 1])
    mids = shapely.points(segments[:, :, :2].mean(axis=1))
    return segments[shapely.distance(footprint.boundary, mids) <= TOLERANCE_M]


def select_closed_gaps(gaps, support, land, bed, bed_shapes, radius, scan_boundary=None):
    """Admit only supported openings with real attachments on both surfaces."""
    bed_tree = shapely.STRtree(bed_shapes)
    selected = []
    records = []
    for part in sorted(coast.polygonal(gaps), key=lambda polygon: (-polygon.area, polygon.bounds)):
        if part.area < MIN_GAP_AREA_M2:
            continue
        land_contact = part.boundary.intersection(land.boundary).length
        bed_contact = part.boundary.intersection(bed.boundary).length
        if part.distance(support.boundary) <= TOLERANCE_M:
            reason = 'open to source support boundary'
        elif min(land_contact, bed_contact) < MIN_CONTACT_M:
            reason = 'missing land or bed attachment'
        else:
            nearby = bed_tree.query(part, predicate='dwithin', distance=radius + 1)
            cut_bed = shapely.union_all(bed_shapes[nearby], grid_size=PRECISION_M)
            if cut_bed.difference(land).difference(support).area > 1e-5:
                reason = 'replacement cut exceeds source support'
            else:
                selected.append(part)
                reason = 'selected'
        record = {
            'bounds_east_north_m': part.bounds,
            'area_m2': part.area,
            'land_contact_m': land_contact,
            'bed_contact_m': bed_contact,
            'disposition': reason,
        }
        if scan_boundary is not None:
            touches_scan = part.distance(scan_boundary) <= TOLERANCE_M
            record['touches_scan_boundary'] = bool(touches_scan)
            if reason == 'open to source support boundary':
                record['boundary_type'] = 'scan limit' if touches_scan else 'interior source eligibility limit'
        records.append(record)
    return shapely.union_all(selected, grid_size=PRECISION_M), records


def support_footprint(corners, lower, upper):
    """Combine consecutive eligible cells into row runs before polygon union."""
    easting, northing = np.rint(corners - lower).astype(int).T
    width, height = np.rint(upper - lower).astype(int)
    mask = np.zeros((height, width), dtype=np.int8)
    mask[northing, easting] = 1
    transitions = np.diff(mask, axis=1, prepend=0, append=0)
    first_row, first_col = np.where(transitions == 1)
    last_row, last_col = np.where(transitions == -1)
    if not np.array_equal(first_row, last_row):
        raise RuntimeError('Unpaired source support cell runs')
    runs = shapely.box(first_col + lower[0], first_row + lower[1],
                       last_col + lower[0], first_row + 1 + lower[1])
    result = shapely.union_all(runs, grid_size=PRECISION_M)
    if abs(result.area - len(corners)) > 1e-5:
        raise RuntimeError('Source support footprint does not match eligible cell count')
    return result


def footprint_cells(corners, footprint):
    """Build cell polygons only around the affected components."""
    possible = np.zeros(len(corners), dtype=bool)
    for part in coast.polygonal(footprint):
        west, south, east, north = part.bounds
        possible |= ((corners >= [west - 1, south - 1]) & (corners <= [east, north])).all(axis=1)
    nearby = corners[possible]
    return shapely.box(*nearby.T, *(nearby + 1).T)


def audit_replacement_coverage(support, original, updated, openings):
    def supported_area(footprint):
        clipped = shapely.intersection(footprint, support, grid_size=PRECISION_M)
        return shapely.union_all(coast.polygonal(clipped), grid_size=PRECISION_M)

    before = supported_area(original)
    after = supported_area(updated)
    loss = shapely.difference(before, after, grid_size=PRECISION_M).area
    gained = shapely.difference(after, before, grid_size=PRECISION_M)
    if loss > 1e-5 or shapely.symmetric_difference(gained, openings, grid_size=PRECISION_M).area > 1e-5:
        raise RuntimeError('Replacement alters coverage outside the selected openings')
    return {'coverage_gained_m2': gained.area, 'coverage_lost_m2': loss}


def audit_retained_seam(rim, retained_bed, replacement):
    points = np.unique(shapely.get_coordinates(shapely.segmentize(rim, 0.25)), axis=0)
    old_z = sample_triangles(retained_bed, points, tolerance=2 * PRECISION_M)
    new_z = sample_triangles(replacement, points, tolerance=2 * PRECISION_M)
    if not points.size or not np.isfinite(np.column_stack((old_z, new_z))).all():
        raise RuntimeError('Missing terrain samples along retained bed seam')
    error = float(np.abs(old_z - new_z).max())
    if error > TOLERANCE_M:
        raise RuntimeError(f'Retained bed seam differs by {error:.4f} m')
    return {
        'retained_bed_rim_length_m': rim.length,
        'retained_bed_rim_samples': len(points),
        'max_retained_bed_rim_error_m': error,
    }


def mesh_arrays(polygons):
    triangles = [shapely.get_coordinates(face)[:3] for tile in polygons
                 for part in coast.polygonal(tile)
                 for face in shapely.get_parts(shapely.constrained_delaunay_triangles(part))]
    points, faces = np.unique(np.round(np.concatenate(triangles), 6), axis=0, return_inverse=True)
    return points, faces.reshape(-1, 3)


def save_mesh(path, xyz, faces):
    used, faces = np.unique(faces.ravel(), return_inverse=True)
    with path.open('x', encoding='ascii', newline='\n') as obj:
        obj.write('# Local easting, northing and height in meters.\n')
        for e, n, z in xyz[used]:
            obj.write(f'v {e:.6f} {n:.6f} {z:.6f}\n')
        for a, b, c in faces.reshape(-1, 3) + 1:
            obj.write(f'f {a} {b} {c}\n')


def project_land_profile(points, seam, seam_delta):
    """Project to the land edge in batches sized by the edge count."""
    batch_size = max(1, 200_000 // len(seam))
    nearest_distance = np.empty(len(points))
    nearest_height = np.empty(len(points))
    correction = np.empty(len(points))
    for start in range(0, len(points), batch_size):
        batch = slice(start, start + batch_size)
        distances, offsets = coast.project_to_edges(points[batch], seam_delta)
        _, heights = coast.project_to_edges(points[batch], seam)
        closest = distances.argmin(axis=1)
        row = np.arange(len(closest))
        nearest_distance[batch] = distances[row, closest]
        nearest_height[batch] = heights[row, closest]
        weights = np.exp(-(distances - nearest_distance[batch, None]) / 0.35)
        correction[batch] = (weights * offsets).sum(axis=1) / weights.sum(axis=1)
    return nearest_distance, nearest_height, correction


def face_normals(points, z, faces):
    a, b, c = np.column_stack((points, z))[faces].transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def relax_interior_grades(points, z, faces, fixed):
    """Smooth only the neighbors of steep faces while holding the whole rim."""
    def steep_faces(normals):
        # Reserve a small margin for the OBJ's quantized vertex heights.
        return np.linalg.norm(normals[:, :2], axis=1) > (MAX_GRADE - 0.0005) * np.abs(normals[:, 2])

    initial = steep_faces(face_normals(points, z, faces))
    if not initial.any():
        return z, {'interior_faces_over_grade_guard_before_relaxation': 0}

    edges = np.unique(np.sort(np.concatenate([
        faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [0, 2]],
    ]), axis=1), axis=0)
    starts, ends = np.vstack((edges, edges[:, ::-1])).T
    weights = 1 / np.linalg.norm(points[starts] - points[ends], axis=1)
    totals = np.bincount(starts, weights=weights, minlength=len(z))
    local = np.zeros(len(z), dtype=bool)
    local[faces[initial]] = True
    for _ in range(3):
        local[starts[local[ends]]] = True
    editable = local & ~fixed
    adjusted = z.copy()
    limit = 0.25
    for _ in range(24):
        means = np.bincount(starts, weights=weights * adjusted[ends], minlength=len(z)) / totals
        adjusted[editable] = np.clip((adjusted[editable] + means[editable]) / 2,
                                     z[editable] - limit, z[editable] + limit)
        if not steep_faces(face_normals(points, adjusted, faces)).any():
            break
    delta = np.abs(adjusted - z)
    return adjusted, {
        'interior_faces_over_grade_guard_before_relaxation': int(initial.sum()),
        'interior_vertices_adjusted': int(np.count_nonzero(delta > 1e-6)),
        'interior_max_vertical_adjustment_m': float(delta.max()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument('--clearance', action='store_true',
                          help='Try 2 cm of clearance beneath existing land where the bed overlaps it.')
    variants.add_argument('--seam-blend', action='store_true',
                          help='Clip to land and match a wider stretch of shoreline around the opening.')
    variants.add_argument('--multi-gap', action='store_true',
                          help='Find and blend closed land-to-bed openings in the wider Lanikai window.')
    variants.add_argument('--expanded-gaps', action='store_true',
                          help='Use the wider v46 source window to resolve previously cropped openings.')
    variants.add_argument('--coast-gaps', action='store_true',
                          help='Repair fully bounded openings across the Kailua and Lanikai source meshes.')
    parser.add_argument('--bounds', type=int, nargs=4, metavar=('WEST', 'SOUTH', 'EAST', 'NORTH'),
                        help='Use a custom window of local east/north meters with --coast-gaps and --scan-only.')
    parser.add_argument('--scan-only', action='store_true',
                        help='Print gap coverage and selection diagnostics without generating meshes.')
    args = parser.parse_args()
    if (args.scan_only and not args.coast_gaps) or (args.bounds and not (args.coast_gaps and args.scan_only)):
        parser.error('--scan-only requires --coast-gaps, and --bounds also requires --scan-only')
    use_coast_sources = args.expanded_gaps or args.coast_gaps
    multi_gap = args.multi_gap or use_coast_sources
    clip_land = args.seam_blend or multi_gap
    suffix, bounds = '', BOUNDS
    if args.coast_gaps:
        suffix, bounds = '_coast_gaps', COAST_GAP_BOUNDS
        if args.bounds:
            bounds = (args.bounds[:2], args.bounds[2:])
    elif args.expanded_gaps:
        suffix, bounds = '_expanded_gaps', EXPANDED_GAP_BOUNDS
    elif args.multi_gap:
        suffix, bounds = '_multi_gap', MULTI_GAP_BOUNDS
    elif args.seam_blend:
        suffix, bounds = '_seam_blend', SEAM_BLEND_BOUNDS
    elif args.clearance:
        suffix = '_clearance'
    output = coast.DERIVED / (TRIAL_NAME + suffix)
    if not args.scan_only and output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')

    pin_radius = SHORE_PIN_RADIUS_M if clip_land else 2 * PRECISION_M
    if multi_gap:
        # A sampled point on a clipped grid edge can be within the audit radius
        # while one of the edge vertices is just outside it.
        pin_radius += 1.5
    plateau = pin_radius if clip_land else 1.0
    blend_radius = plateau + SHORE_FEATHER_M if clip_land else BLEND_RADIUS_M
    coast.LO, coast.HI = map(np.asarray, bounds)
    if (coast.HI <= coast.LO).any():
        parser.error('The scan bounds must have positive width and height')
    lower, upper = coast.ORIGIN + coast.LO, coast.ORIGIN + coast.HI
    corners, source_height, missing_source_nodes = coast.supported_cells()
    if args.coast_gaps:
        support = support_footprint(corners, lower, upper)
    else:
        cells = shapely.box(*corners.T, *(corners + 1).T)
        support = shapely.union_all(cells, grid_size=PRECISION_M)
    ground_sources = ([coast.DERIVED / path for path in V46_SURFACES.values()
                       if coast.DERIVED / path != coast.BED] if use_coast_sources else LAND)
    ground = coast.local_faces(ground_sources, 10)
    ground_footprint = shapely.union_all(shapely.polygons(ground[:, :, :2]), grid_size=PRECISION_M)
    bed_xyz, bed_faces = coast.read_mesh(coast.BED)
    bed_triangles = bed_xyz[bed_faces]
    bed_shapes = shapely.polygons(bed_triangles[:, :, :2])
    nearby = shapely.intersects(bed_shapes, support.envelope.buffer(12))
    bed_footprint = shapely.union_all(bed_shapes[nearby], grid_size=PRECISION_M)
    covered = shapely.union(ground_footprint, bed_footprint, grid_size=PRECISION_M)
    gaps = shapely.difference(support, covered, grid_size=PRECISION_M)
    if multi_gap:
        scan_boundary = shapely.box(*lower, *upper).boundary if args.coast_gaps else None
        gap, gap_records = select_closed_gaps(gaps, support, ground_footprint, bed_footprint,
                                             bed_shapes, blend_radius, scan_boundary)
        if args.scan_only:
            print(json.dumps({
                'scan_bounds_east_north_m': [*lower, *upper],
                'eligible_source_cell_count': len(corners),
                'missing_source_nodes_in_window': missing_source_nodes,
                'selected_gap_area_m2': gap.area,
                'components': gap_records,
            }, indent=2))
            return
        if gap.is_empty:
            raise RuntimeError('No closed and supported land-to-bed openings in the scan window')
    else:
        gap, = [part for part in coast.polygonal(gaps) if part.covers(shapely.Point(GAP_SEED))]
        if gap.distance(support.boundary) <= TOLERANCE_M:
            raise RuntimeError('Seeded gap ends at the source support boundary')

    cut = shapely.distance(gap, bed_shapes) <= blend_radius + 1
    removed_bed = shapely.union_all(bed_shapes[cut], grid_size=PRECISION_M)
    footprint = shapely.union(gap, removed_bed, grid_size=PRECISION_M)
    if clip_land:
        footprint = shapely.difference(footprint, ground_footprint, grid_size=PRECISION_M)
    if footprint.difference(support).area > 1e-5:
        raise RuntimeError('Replacement would extend beyond eligible CUDEM cells')
    retained_near = shapely.union_all(bed_shapes[nearby & ~cut], grid_size=PRECISION_M)
    retained_rim = shapely.intersection(footprint.boundary, retained_near.boundary, grid_size=PRECISION_M)
    if not retained_rim.length:
        raise RuntimeError('Missing retained-bed perimeter')

    if args.coast_gaps:
        cells = footprint_cells(corners, footprint)
    tile_mask = shapely.intersects(cells, footprint)
    clipped = shapely.intersection(cells[tile_mask], footprint, grid_size=PRECISION_M)
    points, faces = mesh_arrays(clipped)
    samples = shapely.points(points)
    nearest_gap = shapely.distance(samples, gap)
    seam = boundary_segments(ground, ground_footprint)
    near_seam = shapely.distance(shapely.linestrings(seam[:, :, :2]), gap) <= blend_radius + 2
    seam = seam[near_seam]
    bed = bed_triangles[nearby]
    old_rim = boundary_segments(bed, bed_footprint)
    old_rim = old_rim[shapely.distance(shapely.linestrings(old_rim[:, :, :2]), gap)
                      <= blend_radius + 14]
    baseline = coast.make_bed_profile(bed, old_rim, source_height)
    bed_height = np.concatenate([baseline(batch)[0] for batch in np.array_split(
        points, max(1, (len(points) + 2047) // 2048))])
    seam_bed_height = baseline(seam[:, :, :2].reshape(-1, 2))[0].reshape(-1, 2)
    seam_delta = np.dstack((seam[:, :, :2], seam[:, :, 2] - seam_bed_height))
    land_distance, land_z, correction = project_land_profile(points, seam, seam_delta)
    pin_land = (land_distance <= 2 * PRECISION_M) & (nearest_gap <= pin_radius)
    pin_bed = shapely.distance(samples, retained_rim) <= PRECISION_M * 2
    if pin_land.sum() < 2 or pin_bed.sum() < 2 or np.any(pin_land & pin_bed):
        raise RuntimeError('Missing or incompatible terrain attachment constraints')

    grade_blend = (1 - coast.smoothstep(land_distance / 15))
    coverage_blend = 1 - coast.smoothstep(np.maximum(nearest_gap - plateau, 0) / (blend_radius - plateau))
    z = bed_height + correction * grade_blend * coverage_blend
    z[pin_land] = land_z[pin_land]
    z[pin_bed] = bed_height[pin_bed]
    # Existing bed may extend under the land in XY. A raised bed must stay
    # beneath the top surface in that inherited overlap.
    over_land = shapely.covers(ground_footprint, samples)
    under_land = sample_triangles(ground, points[over_land])
    land_limit = np.full(len(points), np.inf)
    clearance_m = 0.02 if args.clearance else 0.0
    land_limit[over_land] = np.where(np.isfinite(under_land), under_land - clearance_m, np.inf)
    adjustable = ~(pin_land | pin_bed)
    z[adjustable] = np.minimum(z[adjustable], land_limit[adjustable])
    if not np.isfinite(z).all():
        raise RuntimeError('Missing finite source elevations')

    relaxation = {}
    if use_coast_sources:
        fixed = shapely.distance(samples, footprint.boundary) <= PRECISION_M * 2
        z, relaxation = relax_interior_grades(points, z, faces, fixed | pin_land | pin_bed)
    xyz = np.column_stack((points, np.round(z, 6)))
    normals = face_normals(points, xyz[:, 2], faces)
    if np.any(np.abs(normals[:, 2]) < 1e-10):
        raise RuntimeError('Degenerate face in the replacement')
    grade = np.linalg.norm(normals[:, :2], axis=1) / np.abs(normals[:, 2])
    max_index = grade.argmax()
    if grade[max_index] > MAX_GRADE:
        raise RuntimeError(f'Maximum grade {grade[max_index]:.4f} at {xyz[faces[max_index]].tolist()}. '
                           f'{np.count_nonzero(grade > MAX_GRADE)} faces exceed {MAX_GRADE:.0%}.')
    faces[normals[:, 2] < 0] = faces[normals[:, 2] < 0][:, [0, 2, 1]]

    replacement_shapes = shapely.polygons(points[faces])
    replacement = shapely.union_all(replacement_shapes, grid_size=PRECISION_M)
    footprint_error = replacement.symmetric_difference(footprint).area
    retained_overlap = replacement.intersection(retained_near).area
    new_land_overlap = replacement.difference(removed_bed).intersection(ground_footprint).area
    internal_overlap = abs(float(shapely.area(replacement_shapes).sum()) - replacement.area)
    max_land_error = float(np.max(np.abs(xyz[pin_land, 2] - land_z[pin_land])))
    max_bed_error = float(np.max(np.abs(xyz[pin_bed, 2] - bed_height[pin_bed])))
    if (max(footprint_error, retained_overlap, new_land_overlap, internal_overlap) > 1e-5
            or max(max_land_error, max_bed_error) > TOLERANCE_M):
        raise RuntimeError('Replacement violates area or seam tolerance')

    bed_above_land, near_coplanar_area = land_overlap_audit(xyz[faces], ground)
    if bed_above_land > TOLERANCE_M:
        raise RuntimeError(f'Replacement rises {bed_above_land:.3f} m above existing land')
    edge_lengths = np.linalg.norm(np.roll(xyz[faces], -1, axis=1) - xyz[faces], axis=2)
    min_altitude = float((np.linalg.norm(normals, axis=1) / edge_lengths.max(axis=1)).min())

    result = {
        'gap_seed_east_north_m': None if multi_gap else GAP_SEED,
        'gap_area_m2': gap.area,
        'replacement_area_m2': replacement.area,
        'removed_bed_area_m2': removed_bed.area,
        'removed_bed_faces': int(cut.sum()),
        'replacement_faces': len(faces),
        'retained_bed_overlap_m2': retained_overlap,
        'new_land_overlap_m2': new_land_overlap,
        'internal_overlap_m2': internal_overlap,
        'footprint_error_m2': footprint_error,
        'land_pinned_vertices': int(pin_land.sum()),
        'max_land_error_m': max_land_error,
        'retained_bed_pinned_vertices': int(pin_bed.sum()),
        'max_bed_error_m': max_bed_error,
        'max_bed_above_land_m': bed_above_land,
        'land_overlap_polygons_fully_within_2mm_m2': near_coplanar_area,
        'nominal_clearance_under_land_m': clearance_m,
        'minimum_triangle_altitude_m': min_altitude,
        'max_grade': float(grade.max()),
        'missing_source_nodes_in_window': missing_source_nodes,
        'limitations': 'Source-supported openings and their bed transitions. Grade approximates the join between NOAA datasets with unaligned vertical datums. Existing bed overlap below original land may be retained. Requires Unreal visual and collision checks.',
    }
    if clip_land:
        overlap = replacement.intersection(ground_footprint).area
        if overlap > 1e-5:
            raise RuntimeError('Replacement overlaps the clipped shoreline')
        result.update({'pin_radius_m': pin_radius, 'feather_distance_m': SHORE_FEATHER_M,
                       'replacement_land_overlap_m2': overlap})
        result.update(audit_land_seam(footprint, ground_footprint, ground, xyz[faces], baseline, gap))
    if multi_gap:
        result['scan_bounds_east_north_m'] = [*(coast.ORIGIN + coast.LO), *(coast.ORIGIN + coast.HI)]
        result['land_mesh_sources'] = [path.relative_to(coast.DERIVED).as_posix() for path in ground_sources]
        result['components'] = gap_records
        updated_coverage = shapely.union_all([ground_footprint, retained_near, replacement], grid_size=PRECISION_M)
        result.update(audit_replacement_coverage(support, covered, updated_coverage, gap))
        result.update(audit_retained_seam(retained_rim, bed_triangles[nearby & ~cut], xyz[faces]))
    result.update(relaxation)
    output.mkdir()
    save_mesh(output / 'lanikai_route_replacement.obj', xyz, faces)
    save_mesh(output / 'lanikai_retained_bed.obj', bed_xyz, bed_faces[~cut])
    (output / 'audit.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
