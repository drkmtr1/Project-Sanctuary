"""Build a temporary, invisible blocking rim for the west shallow-collision trial."""

import argparse
import json
from pathlib import Path

import numpy as np
import shapely

import build_west_shallow_collision_trial as shallow


west, east = shallow.west, shallow.east
OUTPUT = shallow.DERIVED / 'noaa_west_wading_guard_trial'
PROFILE = east.ROOT / 'reports/local/candidate-wading-physics.json'
RIBBON_HALF_WIDTH_M = .065
TOPOLOGY_TOL_M = .00002
PORTAL_TRIM_M = .0003
EDGE_END_TOL_M = .02
FLOOR_OVERLAP_M = .20
HEADROOM_MARGIN_M = .20
PORTAL_CLEARANCE_M = .05
SPRINT_SPEED_M_S = 8.  # Tracked first-person event graph.


def pawn_metrics(path):
    result = json.loads(path.read_text(encoding='utf-8'))
    launch = float(result['jump_z_velocity_cm_s']) / 100.
    gravity = -float(result['gravity_z_cm_s2']) / 100.
    hold = float(result['jump_max_hold_time_s'])
    radius = float(result['capsule_radius_cm']) / 100.
    half_height = float(result['capsule_half_height_cm']) / 100.
    step = float(result['max_step_height_cm']) / 100.
    slope = float(result['walkable_floor_angle_deg'])
    waves = np.array(result['wave_amplitudes_cm'], dtype=float) / 100.
    if (not len(waves) or not np.isfinite([launch, gravity, hold, radius, half_height, step, slope, *waves]).all()
            or min(launch, gravity, radius, half_height, step) <= 0. or hold < 0. or radius >= half_height
            or not 0. < slope < 90. or result['jump_max_count'] != 1):
        raise RuntimeError('Requires finite current PIE data for a single-jump capsule and the native ocean')
    # Mirrors GetMaxJumpHeightWithJumpTime in the installed UE movement component.
    rise = launch ** 2 / (2. * gravity) + hold * launch
    # Check surrounding collidable launch terrain through twice the level sprint-jump range.
    launch_radius = (2. * launch / gravity + hold) * SPRINT_SPEED_M_S * 2. + radius
    return {'capsule_radius_m': radius, 'capsule_half_height_m': half_height, 'max_step_height_m': step,
            'walkable_floor_grade': float(np.tan(np.deg2rad(slope))), 'single_jump_max_nominal_rise_m': rise,
            'wave_amplitude_sum_bound_m': float(np.abs(waves).sum()),
            'sprint_speed_from_tracked_graph_m_s': SPRINT_SPEED_M_S, 'local_land_launch_radius_m': launch_radius}


def verify_source_records(records):
    for record in records:
        path = east.ROOT / record['path']
        if east.digest(path) != record['sha256']:
            raise RuntimeError(f'Input no longer matches the verified collision trial: {record["path"]}')


def line_parts(geometry):
    return [part for part in shapely.get_parts(shapely.line_merge(geometry)) if part.length > TOPOLOGY_TOL_M]


def check_portal(line, floor, land_mesh, walkable, strip, metrics):
    """Report one tested-width crossing and the bed/land elevations at the seam."""
    seam_xy = shapely.get_coordinates(shapely.segmentize(line, .08))
    bed_z = east.candidate_triangle_heights(floor, seam_xy)
    land_z = east.candidate_triangle_heights(land_mesh, seam_xy)
    if not np.isfinite(bed_z).all() or not np.isfinite(land_z).all():
        raise RuntimeError('Land portal has no audited physical ground on both sides')
    whole_seam_error = float(np.abs(bed_z - land_z).max())
    required = metrics['capsule_radius_m'] + PORTAL_CLEARANCE_M
    along = np.linspace(0., line.length, int(np.ceil(line.length / .06)) + 1)
    centres = shapely.line_interpolate_point(line, along)
    candidates = np.minimum(shapely.distance(centres, walkable.boundary), shapely.distance(centres, strip))
    jump_route = None
    for index in np.argsort(candidates)[::-1]:
        if candidates[index] < required:
            break
        lead = line.interpolate(max(0., along[index] - .02))
        trail = line.interpolate(min(line.length, along[index] + .02))
        tangent = np.array([trail.x - lead.x, trail.y - lead.y])
        normal = np.array([-tangent[1], tangent[0]]) / np.linalg.norm(tangent)
        centre = np.array([centres[index].x, centres[index].y])
        ends = centre + np.array([-1., 1.])[:, None] * normal * (required + .30)
        crossing = shapely.LineString(ends)
        clearance = min(crossing.distance(walkable.boundary), crossing.distance(strip))
        if clearance < required or not walkable.covers(crossing):
            continue
        foot_heights = east.candidate_triangle_heights(floor, ends)
        land_heights = east.candidate_triangle_heights(land_mesh, ends)
        if not np.array_equal(np.isfinite(foot_heights[:, 1]), ~np.isfinite(land_heights[:, 1])):
            continue
        if np.count_nonzero(np.isfinite(foot_heights[:, 1])) != 1:
            continue
        portal_bed = east.candidate_triangle_heights(floor, centre[None])[0]
        portal_land = east.candidate_triangle_heights(land_mesh, centre[None])[0]
        step = float(np.abs(portal_bed - portal_land).max())
        if not np.isfinite(step) or step > metrics['single_jump_max_nominal_rise_m'] - HEADROOM_MARGIN_M:
            continue
        route_xy = shapely.get_coordinates(shapely.segmentize(crossing, .10))
        # Keep the individual land and bed samples separate so the step is not
        # incorrectly treated as a face grade or filled by the guard.
        route_gradients = []
        for mesh in (floor, land_mesh):
            z = east.candidate_triangle_heights(mesh, route_xy)[:, 1]
            ab = np.linalg.norm(np.diff(route_xy, axis=0), axis=1)
            route_gradients.extend(np.abs(np.diff(z) / ab)[np.isfinite(z[1:]) & np.isfinite(z[:-1])])
        max_grade = max(route_gradients, default=np.inf)
        if max_grade > metrics['walkable_floor_grade']:
            continue
        route = {'kind': 'xyz_matched' if whole_seam_error <= shallow.JOIN_TOLERANCE_M else 'existing_land_step',
                 'length_m': line.length, 'bounds_east_north_m': line.bounds, 'max_seam_z_difference_m': whole_seam_error,
                 'clear_route_radius_m': clearance, 'crossing_east_north_m': centre.tolist(),
                 'crossing_endpoints_east_north_m': ends.tolist(),
                 'crossing_surface_z_m': np.fmax(foot_heights[:, 1], land_heights[:, 1]).tolist(),
                 'crossing_step_m': step, 'crossing_face_grade': float(max_grade),
                 'requires_jump_toward_higher_side': step > metrics['max_step_height_m'] - PORTAL_CLEARANCE_M}
        if not route['requires_jump_toward_higher_side']:
            return route
        if jump_route is None:
            jump_route = route
    if jump_route is not None:
        return jump_route
    raise RuntimeError(f'No verified capsule-width crossing through land portal {line.bounds}')


def solid_ribbon(polygon, bottom, top):
    """Make a watertight extrusion with consistently outward-facing triangles."""
    polygon = shapely.orient_polygons(polygon)
    triangles = []
    for flat in shapely.get_parts(shapely.constrained_delaunay_triangles(polygon)):
        xy = shapely.get_coordinates(shapely.orient_polygons(flat))[:3]
        triangles.append(np.column_stack((xy, np.full(3, top))))
        triangles.append(np.column_stack((xy[::-1], np.full(3, bottom))))
    for ring in [polygon.exterior, *polygon.interiors]:
        points = shapely.get_coordinates(ring)
        for a, b in zip(points[:-1], points[1:]):
            alo, blo = (*a, bottom), (*b, bottom)
            ahi, bhi = (*a, top), (*b, top)
            triangles.extend(((alo, blo, bhi), (alo, bhi, ahi)))
    points, indices = np.unique(np.round(np.asarray(triangles).reshape(-1, 3), 6), axis=0, return_inverse=True)
    faces = indices.reshape(-1, 3)
    xyz = points[faces]
    if np.any(np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1) < 1e-11):
        raise RuntimeError('Ribbon contains a degenerate triangle after serialization')
    directed = np.vstack((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]))
    _, idx, counts = np.unique(np.sort(directed, axis=1), axis=0, return_inverse=True, return_counts=True)
    signs = np.where(directed[:, 0] < directed[:, 1], 1, -1)
    if np.any(counts != 2) or np.any(np.bincount(idx, signs) != 0):
        raise RuntimeError('Ribbon shell is open or has inconsistent winding after serialization')
    local = xyz - points.mean(axis=0)
    volume = np.einsum('ij,ij->i', local[:, 0], np.cross(local[:, 1], local[:, 2])).sum() / 6.
    if volume <= 0. or abs(volume - polygon.area * (top - bottom)) > 1e-6:
        raise RuntimeError('Ribbon shell volume disagrees with the projected guard footprint')
    return points, faces


def analyze(profile):
    metrics = pawn_metrics(profile)
    collider_path = shallow.OUTPUT / 'west_shallow_collision.obj'
    floor_report_path = shallow.OUTPUT / 'audit.json'
    floor_report = json.loads(floor_report_path.read_text(encoding='utf-8'))
    if (floor_report.get('status') != 'passed numerical guards' or not floor_report.get('geometry_generated')
            or not floor_report.get('collision_only')):
        raise RuntimeError('Requires a verified serialized shallow bed collider')
    verify_source_records([*floor_report['inputs'], *floor_report['land_actor_inputs']])
    floor = shallow.read_local(collider_path)
    footprint = west.footprint(floor)
    bed = shallow.read_local(west.OUTPUT / 'retained_bed.obj')
    original = west.footprint(shallow.read_local(shallow.ORIGINAL_BED))
    coverage = original.intersection(west.footprint(bed))
    land, _, _ = east.read_existing(shallow.COAST_WINDOW, east.COMBINED_LIPS)
    land.pop(west.BED, None)
    land['West terrain repair'] = shallow.read_local(west.OUTPUT / 'restored_west_terrain.obj')
    land_union = shapely.union_all([west.footprint(mesh) for mesh in land.values()], grid_size=east.PRECISION_M)
    components = east.coast.polygonal(footprint)
    if (len(components) != floor_report['component_count']
            or len(floor) != floor_report['triangles'] or abs(footprint.area - floor_report['collision_area_m2']) > 1e-5
            or not coverage.buffer(TOPOLOGY_TOL_M).covers(footprint)
            or land_union.intersection(footprint).area > 1e-8):
        raise RuntimeError('Existing collider, CUDEM support or collision coverage changed')
    floor_samples = np.vstack((floor.reshape(-1, 3), floor.mean(axis=1)))
    error = float(np.abs(east.candidate_triangle_heights(bed, floor_samples[:, :2]) - floor_samples[:, 2, None]).max())
    if not np.isfinite(error) or error > shallow.JOIN_TOLERANCE_M:
        raise RuntimeError('Serialized shallow collider no longer matches the displayed bed')

    support = coverage.difference(land_union)
    land_mesh = np.concatenate(list(land.values()))
    records, meshes, all_strips = [], [], []
    for component in components:
        portal = shapely.line_merge(component.boundary.intersection(land_union.boundary))
        exposed = shapely.line_merge(component.boundary.difference(portal))
        # Flat caps and a submillimetre trim leave exact open land portals.
        # The seaward half of the strip is discarded where CUDEM coverage ends.
        strip = exposed.buffer(RIBBON_HALF_WIDTH_M, cap_style='flat').intersection(support)
        strip = shapely.set_precision(strip.difference(portal.buffer(PORTAL_TRIM_M)), 1e-6)
        missing_length = exposed.difference(strip.buffer(TOPOLOGY_TOL_M)).length
        if (strip.is_empty or not strip.is_valid or not len(line_parts(portal)) or missing_length > EDGE_END_TOL_M
                or strip.intersection(portal).length > TOPOLOGY_TOL_M
                or strip.difference(coverage).area > 1e-6 or strip.intersection(land_union).area > 1e-6
                or not exposed.buffer(RIBBON_HALF_WIDTH_M + TOPOLOGY_TOL_M).covers(strip)):
            raise RuntimeError(f'Rim projection leaves coverage, blocks a portal, or has {missing_length:.6f} m of gaps')
        for missing in line_parts(exposed.difference(strip.buffer(TOPOLOGY_TOL_M))):
            if not portal.buffer(EDGE_END_TOL_M).covers(missing):
                raise RuntimeError('Rim has an unblocked gap away from the land portal endpoints')
        walkable = shapely.union_all([component, land_union], grid_size=east.PRECISION_M)
        crossings = [check_portal(line, floor, land_mesh, walkable, strip, metrics) for line in line_parts(portal)]
        rim_xy = shapely.get_coordinates(shapely.segmentize(exposed, .12))
        rim_floor = east.candidate_triangle_heights(floor, rim_xy)
        if not np.isfinite(rim_floor).all():
            raise RuntimeError('Rim contains an unsupported collider edge')
        nearby = exposed.buffer(metrics['local_land_launch_radius_m'])
        close = shapely.intersects(shapely.polygons(land_mesh[:, :, :2]), nearby)
        # Entire intersecting triangles give a conservative bound, including
        # inaccessible nearby land. Use the highest local floor or wave crest.
        highest_land = float(land_mesh[close, :, 2].max(initial=float('-inf')))
        wave_crest = west.WATER_Z + metrics['wave_amplitude_sum_bound_m']
        max_launch = max(highest_land, float(rim_floor.max()), wave_crest)
        top = np.ceil((max_launch + metrics['single_jump_max_nominal_rise_m']
                       + metrics['max_step_height_m'] + metrics['wave_amplitude_sum_bound_m'] + HEADROOM_MARGIN_M) * 100.) / 100.
        bottom = np.floor((float(rim_floor.min()) - FLOOR_OVERLAP_M) * 100.) / 100.
        components_of_strip = east.coast.polygonal(strip)
        meshes.extend(solid_ribbon(piece, bottom, top) for piece in components_of_strip)
        all_strips.append(strip)
        records.append({'collider_component_bounds_east_north_m': component.bounds,
                        'land_portal_total_m': portal.length, 'portal_crossings': crossings,
                        'exposed_perimeter_m': exposed.length, 'uncovered_endpoint_length_m': missing_length,
                        'closed_ribbon_bodies': len(components_of_strip), 'ribbon_area_m2': strip.area,
                        'ribbon_inside_shallow_m2': strip.intersection(component).area,
                        'ribbon_outside_shallow_m2': strip.difference(component).area,
                        'rim_floor_elevation_m': [float(rim_floor.min()), float(rim_floor.max())],
                        'nearby_collidable_land_launch_max_z_m': highest_land,
                        'ribbon_elevation_m': [bottom, top], 'top_above_local_launch_m': top - max_launch})
    strips = shapely.union_all(all_strips)
    if sum(row['ribbon_area_m2'] for row in records) - strips.area > 1e-6:
        raise RuntimeError('Rim bodies of separate shallow components overlap')
    # Clearance must also hold with walls belonging to the other floor components.
    for row in records:
        for portal_record in row['portal_crossings']:
            route = shapely.LineString(portal_record['crossing_endpoints_east_north_m'])
            clearance = min(portal_record['clear_route_radius_m'], route.distance(strips))
            if clearance < metrics['capsule_radius_m'] + PORTAL_CLEARANCE_M:
                raise RuntimeError('An adjacent rim intersects an open capsule route')
            portal_record['clear_route_radius_m'] = clearance
    starts = np.cumsum([0, *(len(v) for v, _ in meshes[:-1])])
    points = np.vstack([v for v, _ in meshes])
    faces = np.vstack([f + start for start, (_, f) in zip(starts, meshes)])
    report = {'status': 'passed numerical guards', 'temporary_invisible_wading_boundary': True, 'collision_only': True,
              'units': 'local East/North/elevation metres; transform as for the shallow floor',
              'engine_collision_requirements': {'complex_as_simple': True, 'double_sided_geometry': True,
                                                 'pawn_collision': 'block', 'can_character_step_up_on': 'ECB_NO',
                                                 'hidden_in_game': True, 'cast_shadow': False},
              'runtime_metrics': metrics, 'approximate_water_plane_m': west.WATER_Z,
              'floor_depth_and_distance_limits_m': [shallow.MAX_DEPTH_M, shallow.MAX_DISTANCE_M],
              'existing_floor_mesh_modified': False, 'vertices': len(points), 'faces': len(faces),
              'projected_ribbon_outside_source_m2': strips.difference(coverage).area,
              'projected_ribbon_overlap_existing_land_m2': strips.intersection(land_union).area,
              'north_source_edge_open_m': floor_report['north_source_edge_open_m'],
              'parts': records, 'input_shallow_audit': east.source_record(floor_report_path),
              'input_shallow_collider': east.source_record(collider_path), 'read_only_pie_profile': east.source_record(profile),
              'limitations': 'Temporary invisible gameplay boundary on the three audited shallow components. Local single-jump envelope and static capsule routes are numerical bounds. Actual import, collision and jump sweeps require Unreal PIE. Outside spawn, global coastline coverage, swimming, water realism and vertical datum alignment remain outside this trial.'}
    return points, faces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pawn-profile', type=Path, default=PROFILE, help='Measured disposable PIE pawn/ocean JSON')
    parser.add_argument('--write', action='store_true', help='Write the candidate after every numerical guard passes')
    args = parser.parse_args()
    if args.write and OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    points, faces, report = analyze(args.pawn_profile.resolve())
    report['geometry_generated'] = args.write
    if args.write:
        OUTPUT.mkdir()
        with (OUTPUT / 'west_wading_guard.obj').open('x', encoding='ascii', newline='\n') as stream:
            stream.write('# Temporary invisible wading boundary. Local metres. Closed ribbons.\n')
            np.savetxt(stream, points, fmt='v %.6f %.6f %.6f')
            np.savetxt(stream, faces + 1, fmt='f %d %d %d')
        with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
