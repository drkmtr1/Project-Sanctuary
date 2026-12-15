"""Evaluate the E1045 hillside slide without exporting or changing terrain."""

import argparse
import json

import numpy as np
import shapely

import build_e1045_inland_coverage_trial as terrain
from build_west_inland_coverage_trial import footprint, measured_height


ROOT = terrain.ROOT
RESTORATION = terrain.OUTPUT.with_name(terrain.OUTPUT.name + '_paired_closure')
LAND = RESTORATION / 'restored_inland_terrain.obj'
TRACE = ROOT / 'reports/local/e1045-paired-longitudinal-v2-frame-walk.json'
PHYSICS = ROOT / 'reports/local/candidate-wading-physics.json'
OUTPUT = ROOT / 'reports/local/e1045-hillside-slide-audit.json'
WINDOW = (1024., -1105., 1078., -1078.)
SOURCE_WINDOW = (1019., -1110., 1083., -1073.)
RESTORED = 'E1045 inland restoration'
START = np.array([1045., -1080.])
GOAL_NORTH_M = -1102.
HEIGHT_EDIT_CAP_M = .35
SEAM_EAST_M = [1041.1, 1048.6]


def read_local(bounds):
    meshes, _, sources = terrain.read_existing(bounds, terrain.COMBINED_LIPS)
    meshes.pop(terrain.BED_ACTOR, None)
    points, faces = terrain.coast.read_mesh(LAND)
    selected = shapely.intersects(shapely.polygons(points[faces, :2]), shapely.box(*bounds))
    used, faces = np.unique(faces[selected], return_inverse=True)
    points, faces = points[used], faces.reshape(-1, 3)
    return {**meshes, RESTORED: points[faces]}, points, faces, sources


def source_triangles(grid, complete, transform):
    row, col = np.nonzero(complete)
    east, north = transform * (col, row)
    width, height = transform.a, transform.e
    nw = np.column_stack((east, north, grid[row, col]))
    ne = np.column_stack((east + width, north, grid[row, col + 1]))
    sw = np.column_stack((east, north + height, grid[row + 1, col]))
    se = np.column_stack((east + width, north + height, grid[row + 1, col + 1]))
    return np.concatenate((np.stack((nw, ne, sw), axis=1), np.stack((se, sw, ne), axis=1)))


def segment_summary(values):
    values = np.asarray(values)
    return {'samples': len(values), 'median': float(np.median(values)),
            'p90': float(np.percentile(values, 90)), 'max': float(values.max())} if len(values) else None


def trace_receivers(meshes, native_faces, route_xy, route_airborne, limit):
    sample_points = shapely.points(route_xy)
    report, received = {}, np.zeros(len(route_xy), dtype=bool)
    source_index, faces = shapely.STRtree(shapely.polygons(native_faces[:, :, :2])).query(sample_points, predicate='covered_by')
    native_face_grade = np.zeros(len(route_xy))
    np.maximum.at(native_face_grade, source_index, terrain.face_grades(native_faces)[faces])
    if len(np.unique(source_index)) != len(route_xy):
        raise RuntimeError('The recorded gameplay path exits native source support')
    for name, mesh in meshes.items():
        idx, face = shapely.STRtree(shapely.polygons(mesh[:, :, :2])).query(sample_points, predicate='covered_by')
        if not len(idx):
            continue
        mask = np.zeros(len(route_xy), dtype=bool)
        mask[idx] = True
        received |= mask
        grade = np.zeros(len(route_xy))
        np.maximum.at(grade, idx, terrain.face_grades(mesh)[face])
        report[name] = {'all_frames': int(mask.sum()), 'airborne_frames': int((mask & route_airborne).sum()),
                        'projected_face_grade': segment_summary(grade[mask]),
                        'native_face_grade': segment_summary(native_face_grade[mask]),
                        'installed_over_limit_while_native_under_limit_frames':
                            int((mask & (grade > limit) & (native_face_grade <= limit)).sum()),
                        'both_above_walkable_limit_frames': int((mask & (grade > limit) & (native_face_grade > limit)).sum())}
    if not received.all():
        raise RuntimeError('At least one recorded position has no projected installed receiver')
    return report


def seam_certificate(meshes, limit):
    sections = []
    strip = footprint(meshes[RESTORED]).buffer(terrain.PRECISION_M)
    for north in np.arange(-1103.5, -1079.5, .5):
        xy = np.column_stack((SEAM_EAST_M, [north, north]))
        z = terrain.candidate_triangle_heights(meshes[RESTORED], xy)[:, 1]
        neighbors = np.array([terrain.candidate_triangle_heights(mesh, xy)[:, 1]
                              for actor, mesh in meshes.items() if actor != RESTORED])
        if not np.isfinite(z).all() or not np.isfinite(neighbors).any(axis=0).all():
            raise RuntimeError(f'No pinned adjacent terrain at N {north}')
        seam_error = float(np.nanmax(np.abs(neighbors - z)))
        if seam_error > terrain.JOIN_ERROR_M:
            raise RuntimeError(f'Existing seam disagrees at N {north} by {seam_error:.6f} m')
        span = shapely.LineString(xy)
        if not strip.covers(span):
            raise RuntimeError(f'The fixed-endpoint bound at N {north} crosses a footprint opening')
        grade = float(np.abs(np.diff(z))[0] / span.length)
        sections.append({'north_m': north, 'west_east_elevation_m': z.tolist(),
                         'necessary_grade_lower_bound': grade, 'seam_height_error_m': seam_error})
    return {'east_endpoints_m': SEAM_EAST_M, 'sections': sections,
            'sections_exceeding_walkable_grade': sum(section['necessary_grade_lower_bound'] > limit for section in sections),
            'maximum_necessary_grade': max(section['necessary_grade_lower_bound'] for section in sections)}


def straight_native_profile(grid, complete, transform, limit):
    xy = np.column_stack((np.full(89, START[0]), np.linspace(START[1], GOAL_NORTH_M, 89)))
    z = measured_height(grid, complete, transform, xy)
    horizontal = np.abs(xy[:, None, 1] - xy[None, :, 1])
    adjusted = np.maximum(np.abs(z[:, None] - z[None, :]) - 2. * HEIGHT_EDIT_CAP_M, 0.)
    lower = np.divide(adjusted, horizontal, out=np.zeros_like(adjusted), where=horizontal > 0.)
    first, last = np.unravel_index(lower.argmax(), lower.shape)
    grade = np.abs(np.diff(z)) / .25
    return {'native_height_range_m': [float(z.min()), float(z.max())], 'peak_sampled_native_grade': float(grade.max()),
            'segments': len(grade), 'segments_exceeding_walkable_grade': int((grade > limit).sum()),
            'lower_bound_even_with_source_height_cap': float(lower[first, last]), 'height_cap_m': HEIGHT_EDIT_CAP_M,
            'witness_north_m': [float(xy[first, 1]), float(xy[last, 1])], 'witness_z_m': [float(z[first]), float(z[last])]}


def feasible_connectivity(meshes, limit, radius):
    walkable = [shapely.union_all(shapely.polygons(mesh[terrain.face_grades(mesh) <= limit, :, :2]),
                                 grid_size=terrain.PRECISION_M) for mesh in meshes]
    region = shapely.union_all(walkable, grid_size=terrain.PRECISION_M).intersection(shapely.box(*WINDOW))
    point = shapely.Point(START)
    results = {}
    for clearance in (0., radius):
        parts = terrain.coast.polygonal(region.buffer(-clearance))
        reached = [part for part in parts if part.bounds[1] <= GOAL_NORTH_M]
        start_component = [part for part in parts if part.covers(point)]
        results[str(clearance)] = {'nearest_clear_ground_to_origin_m': min(part.distance(point) for part in parts),
                                   'furthest_south_from_origin_m': min((part.bounds[1] for part in start_component), default=None),
                                   'nearest_component_reaching_goal_m': min((part.distance(point) for part in reached), default=None),
                                   'goal_reachable_from_origin': bool(any(part.covers(point) for part in reached))}
    return results


def bounded_shape_trial(points, faces, native, early, radius, limit):
    existing = terrain.face_grades(points[faces])
    source_on_mesh = terrain.face_grades(native[faces])
    triangles = shapely.polygons(points[faces, :2])
    track = shapely.LineString(early).buffer(radius)
    target = (existing > limit) & (source_on_mesh <= limit) & shapely.intersects(triangles, track)
    restored_boundary = footprint(points[faces]).boundary
    fixed = shapely.dwithin(shapely.points(points[:, :2]), restored_boundary, 2. * terrain.PRECISION_M)
    editable = np.zeros(len(points), dtype=bool)
    editable[faces[target]] = True
    for _ in range(3):
        editable[faces[editable[faces].any(axis=1)]] = True
    editable &= ~fixed
    incident = editable[faces].any(axis=1)
    used, local_faces = np.unique(faces[incident], return_inverse=True)
    local_faces = local_faces.reshape(-1, 3)
    active = editable[used]
    base_z, source_z = points[used, 2], native[used, 2]
    # Preserve existing departures from measured terrain where true seams require them.
    # Elsewhere no new deviation beyond the fixed small local cap is accepted.
    source_cap = np.maximum(np.abs(base_z - source_z), HEIGHT_EDIT_CAP_M) + 1e-8
    low = np.where(active, np.maximum(base_z - HEIGHT_EDIT_CAP_M, source_z - source_cap), base_z)
    high = np.where(active, np.minimum(base_z + HEIGHT_EDIT_CAP_M, source_z + source_cap), base_z)
    ceilings = np.maximum(existing[incident], limit - .0001)
    ceilings[target[incident]] = limit - .002
    trial, solver = terrain.solve_grade_closure(base_z, low, high, local_faces, terrain.gradients(points[faces[incident]]), ceilings)
    report = {'track_radius_m': radius, 'target_faces': int(target.sum()), 'editable_vertices': int(editable.sum()),
              'tested_incident_faces': int(incident.sum()), 'fixed_boundary_vertices': int(fixed.sum()), 'solver': solver}
    if trial is None:
        return report
    adjusted = points.copy()
    adjusted[used, 2] = np.round(trial, 6)
    final = terrain.face_grades(adjusted[faces])
    delta = np.abs(adjusted[:, 2] - points[:, 2])
    if (np.any(delta[fixed] != 0.) or np.any(final[target] > limit)
            or np.any((existing <= limit) & (final > limit))
            or np.any(final[incident] > ceilings + .0001)):
        raise RuntimeError('The proposed narrow fit violates a seam or creates a new steep face')
    frame_ids, frame_faces = shapely.STRtree(triangles).query(shapely.points(early), predicate='covered_by')
    before_frames = np.zeros(len(early))
    after_frames = np.zeros(len(early))
    np.maximum.at(before_frames, frame_ids, existing[frame_faces])
    np.maximum.at(after_frames, frame_ids, final[frame_faces])
    report.update({'verified_without_export': True, 'maximum_additional_height_change_m': float(delta.max()),
                   'vertices_changed': int((delta > terrain.PRECISION_M).sum()),
                   'early_projected_frames_over_limit_before_after': [int((before_frames > limit).sum()),
                                                                      int((after_frames > limit).sum())],
                   'maximum_target_grade_before_after': [float(existing[target].max()), float(final[target].max())]})
    return report


def analyze():
    profile = json.loads(PHYSICS.read_text(encoding='utf-8'))
    limit = float(np.tan(np.deg2rad(profile['walkable_floor_angle_deg'])))
    radius = profile['capsule_radius_cm'] / 100.
    if not .90 < limit < 1.10 or not .25 < radius < .50:
        raise RuntimeError('Unfamiliar pawn movement parameters')
    rows = json.loads(TRACE.read_text(encoding='utf-8'))['routes']['n1080']
    xyz = np.array([[row['x'] / 100., -row['y'] / 100., row['z'] / 100.] for row in rows])
    t = np.array([row['t'] for row in rows])
    airborne = ~np.array([row['grounded'] for row in rows])
    meshes, points, faces, records = read_local(WINDOW)
    grid, complete, transform, support, source = terrain.read_native_source(SOURCE_WINDOW)
    fitted_native = points.copy()
    fitted_native[:, 2] = measured_height(grid, complete, transform, points[:, :2])
    native_faces = source_triangles(grid, complete, transform)
    return {'status': 'diagnostic only', 'geometry_generated': False, 'window_east_north_m': WINDOW,
            'measured_capsule_radius_m': radius, 'measured_walkable_face_grade': limit,
            'native_source_coverage_of_window': support.intersection(shapely.box(*WINDOW)).area / shapely.box(*WINDOW).area,
            'coordinate_system': 'Local East, North and project elevation in metres; Unreal Y represents negative North.',
            'trace_frames': len(rows), 'airborne_frames': int(airborne.sum()),
            'first_east_crossing_of_retained_seam_s': float(t[np.flatnonzero(xyz[:, 0] > SEAM_EAST_M[1])[0]]),
            'trace_start_end_capsule_location_m': xyz[[0, -1]].tolist(),
            'trace_receivers': trace_receivers(meshes, native_faces, xyz[:, :2], airborne, limit),
            'fixed_seam_certificate': seam_certificate(meshes, limit),
            'straight_native_profile': straight_native_profile(grid, complete, transform, limit),
            'walkable_area_connectivity': {'installed': feasible_connectivity(list(meshes.values()), limit, radius),
                                           'untouched_native_source': feasible_connectivity([native_faces], limit, radius)},
            'partial_shape_trials': [bounded_shape_trial(points, faces, fitted_native, xyz[t < 1.80, :2], width, limit)
                                     for width in (.40, .65)],
            'inputs': [terrain.source_record(p) for p in (LAND, RESTORATION / 'audit.json', TRACE, PHYSICS)],
            'native_source': source, 'installed_inputs': records,
            'limitations': 'Frame locations are vertical projections of recorded capsule centers, not Unreal sweep contacts. '
                           'Area connectivity requires the full capsule footprint to stay on eligible faces, a conservative test. '
                           'The partial numerical fit targets introduced steep faces before 1.8 s and cannot establish gameplay or full hillside feasibility.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write the diagnostic report without exporting geometry')
    args = parser.parse_args()
    if args.write and OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    report = analyze()
    if args.write:
        with OUTPUT.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ('fixed_seam_certificate', 'native_source', 'installed_inputs', 'inputs')}, indent=2))


if __name__ == '__main__':
    main()
