"""Replace the shallow bed at a source-supported Lanikai gap.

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


TRIAL_NAME = 'noaa_lanikai_route_bed_replacement_trial'
LAND = [coast.DERIVED / source for source in (
    'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj',
    'noaa_10335_lanikai_experiment/lanikai_stitch.obj',
    'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj',
    'noaa_10335_lanikai_cutout_experiment/aoi_10m.obj',
    'noaa_10335_coast_detail_experiment_compact/coast_5m_cutout.obj',
)]
BOUNDS = ([1140, -409], [1210, -337])
GAP_SEED = (1173.23, -373.0)
PRECISION_M = 0.000001
TOLERANCE_M = 0.002
BLEND_RADIUS_M = 16.0
MAX_GRADE = 0.5


def sample_triangles(triangles, points):
    projection = shapely.polygons(triangles[:, :, :2])
    tree = shapely.STRtree(projection)
    point_id, face_id = tree.query(shapely.points(points), predicate='covered_by')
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


def boundary_segments(triangles, footprint):
    edges = Counter(coast.edge(a, b) for face in triangles
                    for a, b in zip(face, np.roll(face, -1, axis=0)))
    segments = np.asarray([pair for pair, count in edges.items() if count == 1])
    mids = shapely.points(segments[:, :, :2].mean(axis=1))
    return segments[shapely.distance(footprint.boundary, mids) <= TOLERANCE_M]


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clearance', action='store_true',
                        help='Try 2 cm of clearance beneath existing land where the bed overlaps it.')
    args = parser.parse_args()
    output = coast.DERIVED / (TRIAL_NAME + ('_clearance' if args.clearance else ''))
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')

    coast.LO, coast.HI = map(np.asarray, BOUNDS)
    corners, source_height, missing_source_nodes = coast.supported_cells()
    cells = shapely.box(*corners.T, *(corners + 1).T)
    support = shapely.union_all(cells, grid_size=PRECISION_M)
    ground = coast.local_faces(LAND, 10)
    ground_footprint = shapely.union_all(shapely.polygons(ground[:, :, :2]), grid_size=PRECISION_M)
    bed_xyz, bed_faces = coast.read_mesh(coast.BED)
    bed_triangles = bed_xyz[bed_faces]
    bed_shapes = shapely.polygons(bed_triangles[:, :, :2])
    nearby = shapely.intersects(bed_shapes, support.envelope.buffer(12))
    bed_footprint = shapely.union_all(bed_shapes[nearby], grid_size=PRECISION_M)
    covered = shapely.union(ground_footprint, bed_footprint, grid_size=PRECISION_M)
    gaps = shapely.difference(support, covered, grid_size=PRECISION_M)
    gap, = [part for part in coast.polygonal(gaps) if part.covers(shapely.Point(GAP_SEED))]
    if gap.distance(support.boundary) <= TOLERANCE_M:
        raise RuntimeError('Seeded gap ends at the source support boundary')

    cut = shapely.distance(gap, bed_shapes) <= BLEND_RADIUS_M + 1
    removed_bed = shapely.union_all(bed_shapes[cut], grid_size=PRECISION_M)
    footprint = shapely.union(gap, removed_bed, grid_size=PRECISION_M)
    if footprint.difference(support).area > 1e-5:
        raise RuntimeError('Replacement would extend beyond eligible CUDEM cells')
    retained_near = shapely.union_all(bed_shapes[nearby & ~cut], grid_size=PRECISION_M)
    retained_rim = shapely.intersection(footprint.boundary, retained_near.boundary, grid_size=PRECISION_M)
    if not retained_rim.length:
        raise RuntimeError('Missing retained-bed perimeter')

    tile_mask = shapely.intersects(cells, footprint)
    clipped = shapely.intersection(cells[tile_mask], footprint, grid_size=PRECISION_M)
    points, faces = mesh_arrays(clipped)
    samples = shapely.points(points)
    nearest_gap = shapely.distance(samples, gap)
    seam = boundary_segments(ground, ground_footprint)
    near_seam = shapely.distance(shapely.linestrings(seam[:, :, :2]), gap) <= BLEND_RADIUS_M + 2
    seam = seam[near_seam]
    bed = bed_triangles[nearby]
    old_rim = boundary_segments(bed, bed_footprint)
    old_rim = old_rim[shapely.distance(shapely.linestrings(old_rim[:, :, :2]), gap)
                      <= BLEND_RADIUS_M + 14]
    baseline = coast.make_bed_profile(bed, old_rim, source_height)
    bed_height = baseline(points)[0]
    seam_bed_height = baseline(seam[:, :, :2].reshape(-1, 2))[0].reshape(-1, 2)
    seam_delta = np.dstack((seam[:, :, :2], seam[:, :, 2] - seam_bed_height))
    distances, offsets = coast.project_to_edges(points, seam_delta)
    _, land_height = coast.project_to_edges(points, seam)
    row = np.arange(len(points))
    closest = distances.argmin(axis=1)
    land_distance = distances[row, closest]
    land_z = land_height[row, closest]
    weights = np.exp(-(distances - land_distance[:, None]) / 0.35)
    correction = (weights * offsets).sum(axis=1) / weights.sum(axis=1)
    pin_land = (land_distance <= PRECISION_M * 2) & (nearest_gap <= PRECISION_M * 2)
    pin_bed = shapely.distance(samples, retained_rim) <= PRECISION_M * 2
    if pin_land.sum() < 2 or pin_bed.sum() < 2 or np.any(pin_land & pin_bed):
        raise RuntimeError('Missing or incompatible terrain attachment constraints')

    grade_blend = (1 - coast.smoothstep(land_distance / 15))
    coverage_blend = 1 - coast.smoothstep(np.maximum(nearest_gap - 1, 0) / (BLEND_RADIUS_M - 1))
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

    xyz = np.column_stack((points, np.round(z, 6)))
    a, b, c = xyz[faces].transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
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
        'gap_seed_east_north_m': GAP_SEED,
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
        'limitations': 'One source-supported gap and its bed transition. Grade approximates the join between NOAA datasets with unaligned vertical datums. Existing bed overlap below original land may be retained. Requires Unreal visual and collision checks.',
    }
    output.mkdir()
    save_mesh(output / 'lanikai_route_replacement.obj', xyz, faces)
    save_mesh(output / 'lanikai_retained_bed.obj', bed_xyz, bed_faces[~cut])
    (output / 'audit.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
