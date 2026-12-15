"""Build a temporary land-side collision rim at the open west NOAA source edges."""

import argparse
import json
from pathlib import Path

import numpy as np
import shapely

import build_west_wading_guard_trial as wading


shallow, west, east = wading.shallow, wading.west, wading.east
OUTPUT = shallow.DERIVED / 'noaa_west_source_edge_guard_trial'
WINDOW = shallow.COAST_WINDOW
CORNER_AUDIT_RADIUS_M = 6.
EDGE_SAMPLE_M = .15
JOINT_GAP_M = .001
RIBBON_INSET_M = .065
NW_SOURCE_EDGE_END = np.array([-1051.4, 714.140095])


def passed_report(path, key):
    report = json.loads(path.read_text(encoding='utf-8'))
    if report.get('status') != 'passed numerical guards' or report.get('geometry_generated') is not True or not report.get(key):
        raise RuntimeError(f'Expected verified prerequisite {path}')
    return report


def previous_guard():
    path = wading.OUTPUT / 'west_wading_guard.obj'
    audit_path = wading.OUTPUT / 'audit.json'
    audit = passed_report(audit_path, 'temporary_invisible_wading_boundary')
    if audit.get('collision_only') is not True:
        raise RuntimeError('The existing shallow guard must be hidden collision only')
    wading.verify_source_records([audit['input_shallow_collider'], audit['input_shallow_audit'], audit['read_only_pie_profile']])
    vertices, faces = east.coast.read_mesh(path)
    if len(vertices) != audit['vertices'] or len(faces) != audit['faces']:
        raise RuntimeError('The existing shallow guard changed since verification')
    cap_triangles = vertices[faces]
    caps = shapely.polygons(cap_triangles[:, :, :2])
    valid = shapely.area(caps) > 1e-11
    return shapely.union_all(caps[valid], grid_size=east.PRECISION_M), caps[valid], cap_triangles[valid], audit, path, audit_path


def landward_route_samples(line, restored_shape, all_land, terrain, prior_guard, rim, metrics):
    """Measure pretrial departure exposure and clearance on the retained land side."""
    sample_parts = shapely.get_coordinates(shapely.segmentize(line, EDGE_SAMPLE_M))
    a, b = sample_parts[:-1], sample_parts[1:]
    length = np.linalg.norm(b - a, axis=1)
    if np.any(length <= 0.):
        raise RuntimeError('Zero-length source-edge sample')
    centre = (a + b) * .5
    n = ((b - a) / length[:, None])[:, [1, 0]] * [-1., 1.]
    inward_left = shapely.covers(restored_shape, shapely.points(centre + n * .03))
    inward_right = shapely.covers(restored_shape, shapely.points(centre - n * .03))
    if np.any(inward_left == inward_right):
        raise RuntimeError('Could not identify which side of the source edge is supported')
    n[inward_right] *= -1.
    foot_xy = centre[:, None, :] + n[:, None, :] * np.linspace(1.25, 0, 26)[None, :, None]
    zs = east.candidate_triangle_heights(terrain, foot_xy.reshape(-1, 2))[:, 1].reshape(len(centre), 26)
    before = shapely.linestrings(np.stack([foot_xy[:, 0], centre - n * .5], axis=1))
    at_start = shapely.points(foot_xy[:, 0])
    route_clearance = metrics['capsule_radius_m'] + wading.PORTAL_CLEARANCE_M
    walkable = (shapely.covers(all_land.buffer(-(route_clearance + RIBBON_INSET_M)), at_start)
                & np.isfinite(zs).all(axis=1)
                & (np.max(np.abs(np.diff(zs, axis=1)) / .05, axis=1) <= metrics['walkable_floor_grade']))
    previously_open = walkable & ~shapely.intersects(before, prior_guard)
    now_open = previously_open & ~shapely.intersects(before, rim)
    if np.any(now_open & (length >= JOINT_GAP_M)):
        raise RuntimeError('An audited land departure can bypass the source-edge guard')
    inland = shapely.distance(at_start[walkable], rim)
    indices = np.flatnonzero(previously_open)
    if not len(indices) or float(inland.min(initial=np.inf)) < route_clearance:
        raise RuntimeError('Guard crowds a sampled inboard land route')
    former = indices[len(indices) // 2]
    return {'sampled_previously_open_approach_m': float(length[previously_open].sum()),
            'sampled_open_with_new_rim_m': float(length[now_open].sum()),
            'min_inboard_sample_clearance_to_rim_m': float(inland.min()),
            'approach_start_east_north_m': foot_xy[former, 0].tolist(),
            'approach_edge_east_north_m': centre[former].tolist(),
            'approach_start_elevation_m': float(zs[former, 0])}


def check_joins(line, strip, bottom, top, whole_land, other, guard, caps, triangles, metrics):
    endpoints = []
    first, last = shapely.get_coordinates(line)[[0, -1]]
    for xy in (first, last):
        point = shapely.Point(xy)
        gap = point.distance(guard)
        entry = {'east_north_m': xy.tolist(), 'old_shallow_guard_gap_m': gap}
        if gap <= JOINT_GAP_M:
            faces = shapely.intersects(caps, point.buffer(JOINT_GAP_M * 4.))
            guard_z = triangles[faces, :, 2]
            if not guard_z.size:
                raise RuntimeError('No existing guard collision cap at a reported joint')
            common_height = min(top, guard_z.max()) - max(bottom, guard_z.min())
            if (point.distance(strip) > JOINT_GAP_M
                    or common_height < 2. * metrics['capsule_half_height_m'] + metrics['single_jump_max_nominal_rise_m']):
                raise RuntimeError('Insufficient plan or vertical overlap for a capsule at the shallow guard junction')
            entry.update(kind='existing_shallow_guard', shared_vertical_blocking_height_m=float(common_height))
        elif point.distance(other) <= JOINT_GAP_M and np.linalg.norm(xy - NW_SOURCE_EDGE_END) <= JOINT_GAP_M:
            near = point.buffer(CORNER_AUDIT_RADIUS_M)
            unguarded_old_edge = whole_land.boundary.intersection(other.boundary).intersection(near)
            unguarded_old_edge = unguarded_old_edge.difference(shapely.union(strip, guard).buffer(JOINT_GAP_M))
            entry.update(kind='existing_land_seam_with_separate_open_coarse_edge',
                         nearby_unguarded_older_edge_m=unguarded_old_edge.length,
                         nearby_unguarded_older_edge_bounds_east_north_m=unguarded_old_edge.bounds)
        else:
            raise RuntimeError(f'Unexpected open source-edge endpoint at {xy.tolist()}')
        endpoints.append(entry)
    return endpoints


def check_neighbor_passage(terrain, all_land, strip, old_guard, metrics):
    """Preserve the dry path through the Northwest coarse/fine terrain join."""
    ends = NW_SOURCE_EDGE_END + np.array([[-.75, -3.], [.75, -3.]])
    path = shapely.LineString(ends)
    clearance = min(path.distance(all_land.boundary), path.distance(strip), path.distance(old_guard))
    xy = shapely.get_coordinates(shapely.segmentize(path, .05))
    z = east.candidate_triangle_heights(terrain, xy)
    grade = float(np.max(np.abs(np.diff(z[:, 1])) / np.linalg.norm(np.diff(xy, axis=0), axis=1)))
    if (clearance < metrics['capsule_radius_m'] + wading.PORTAL_CLEARANCE_M or not all_land.covers(path)
            or not np.isfinite(z).all() or grade > metrics['walkable_floor_grade']):
        raise RuntimeError('Proposed boundary obstructs the retained Northwest land-to-land connection')
    return {'east_north_endpoints_m': ends.tolist(), 'clear_route_radius_m': clearance, 'peak_route_grade': grade}


def analyze(profile):
    metrics = wading.pawn_metrics(profile)
    old_guard, old_caps, old_triangles, old_audit, old_guard_path, old_audit_path = previous_guard()
    if metrics != old_audit['runtime_metrics']:
        raise RuntimeError('Pawn and wave parameters no longer match the adjacent guard')
    base_audit_path = west.OUTPUT / 'audit.json'
    base_audit = passed_report(base_audit_path, 'terrain_fit')
    restored_path = west.OUTPUT / 'restored_west_terrain.obj'
    retained_bed_path = west.OUTPUT / 'retained_bed.obj'
    floor_path = shallow.OUTPUT / 'west_shallow_collision.obj'
    restored_mesh = shallow.read_local(restored_path)
    restored = west.footprint(restored_mesh)
    bed = west.footprint(shallow.read_local(retained_bed_path))
    floor = west.footprint(shallow.read_local(floor_path))
    land, _, records = east.read_existing(WINDOW, east.COMBINED_LIPS)
    land.pop(west.BED, None)
    declared = json.loads((shallow.OUTPUT / 'audit.json').read_text(encoding='utf-8'))
    for path in (restored_path, retained_bed_path):
        expected = next(row for row in declared['inputs'] if row['path'] == path.relative_to(east.ROOT).as_posix())
        wading.verify_source_records([expected])
    other = shapely.union_all([west.footprint(mesh) for mesh in land.values()], grid_size=east.PRECISION_M)
    terrain = np.concatenate([restored_mesh, *land.values()])
    all_land = shapely.union(restored, other, grid_size=east.PRECISION_M)
    _, _, _, support, source = east.read_native_source(WINDOW)
    occupied_other = shapely.union(bed, other, grid_size=east.PRECISION_M)
    free = restored.boundary.difference(occupied_other).intersection(shapely.box(*WINDOW))
    lines = wading.line_parts(free.intersection(support.boundary.buffer(west.XY_TOL)))
    recorded_m = base_audit['unattached_perimeter_m']
    if len(lines) != 5 or abs(sum(line.length for line in lines) - recorded_m) > JOINT_GAP_M:
        raise RuntimeError('Open native edge changed or is truncated by source/window clipping')
    parts, pieces, meshes = [], [], []
    for line in lines:
        if line.length < JOINT_GAP_M:
            raise RuntimeError('Ambiguous tiny source-edge component')
        # Give the blocker physical thickness on measured land only.
        strip = line.buffer(RIBBON_INSET_M, cap_style='flat').intersection(restored).intersection(support)
        strip = shapely.simplify(shapely.set_precision(strip.difference(old_guard), 1e-6), 1e-6)
        missed = float(line.difference(shapely.union(strip, old_guard).buffer(wading.TOPOLOGY_TOL_M)).length)
        if (strip.is_empty or not strip.is_valid or missed > JOINT_GAP_M
                or strip.difference(support.intersection(restored)).area > 1e-6
                or strip.intersection(other.union(floor).union(old_guard)).area > 1e-6
                or not line.buffer(RIBBON_INSET_M + wading.TOPOLOGY_TOL_M).covers(strip)):
            raise RuntimeError(f'Unsupported ribbon, undesirable overlap or source-edge exposure ({missed:.6f} m)')
        pieces.append(strip)
        samples = shapely.get_coordinates(shapely.segmentize(line, EDGE_SAMPLE_M))
        ground_z = east.candidate_triangle_heights(restored_mesh, samples)
        if not np.isfinite(ground_z).all():
            raise RuntimeError('No exact physical land under source edge')
        approach = line.buffer(metrics['local_land_launch_radius_m'])
        candidates = shapely.intersects(shapely.polygons(terrain[:, :, :2]), approach)
        local_launch = max(float(terrain[candidates, :, 2].max()), west.WATER_Z + metrics['wave_amplitude_sum_bound_m'])
        top = np.ceil((local_launch + metrics['single_jump_max_nominal_rise_m'] + metrics['max_step_height_m']
                       + metrics['wave_amplitude_sum_bound_m'] + wading.HEADROOM_MARGIN_M) * 100.) / 100.
        bottom = np.floor((float(ground_z.min()) - wading.FLOOR_OVERLAP_M) * 100.) / 100.
        joins = check_joins(line, strip, bottom, top, all_land, other, old_guard, old_caps, old_triangles, metrics)
        coverage = landward_route_samples(line, restored, all_land, terrain, old_guard, strip, metrics)
        bodies = east.coast.polygonal(strip)
        meshes.extend(wading.solid_ribbon(body, bottom, top) for body in bodies)
        parts.append({'length_m': line.length, 'bounds_east_north_m': line.bounds, 'projected_area_m2': strip.area,
                      'closed_ribbon_bodies': len(bodies), 'uncovered_edge_m': missed, 'joins': joins,
                      'source_edge_elevation_m': [float(ground_z.min()), float(ground_z.max())],
                      'ribbon_elevation_m': [bottom, top], 'nearby_land_launch_max_z_m': local_launch,
                      **coverage})
    total = shapely.union_all(pieces)
    if sum(strip.area for strip in pieces) - total.area > 1e-6:
        raise RuntimeError('Projected source-edge ribbons overlap each other')
    for group in old_audit['parts']:
        for portal in group['portal_crossings']:
            crossing = shapely.LineString(portal['crossing_endpoints_east_north_m'])
            if total.distance(crossing) < metrics['capsule_radius_m'] + wading.PORTAL_CLEARANCE_M:
                raise RuntimeError('A source-edge guard obstructs a verified shallow-water portal')
    passage = check_neighbor_passage(terrain, all_land, total, old_guard, metrics)
    joins = [joint for row in parts for joint in row['joins']]
    if sum(joint['kind'] == 'existing_shallow_guard' for joint in joins) != 9:
        raise RuntimeError('Unexpected count of existing shallow guard joins')
    starts = np.cumsum([0, *(len(v) for v, _ in meshes[:-1])])
    points = np.vstack([v for v, _ in meshes])
    faces = np.vstack([f + start for start, (_, f) in zip(starts, meshes)])
    report = {'status': 'passed numerical guards', 'temporary_invisible_source_edge_boundary': True,
              'collision_only': True, 'engine_collision_requirements': old_audit['engine_collision_requirements'],
              'runtime_metrics': metrics, 'units': old_audit['units'], 'source': source, 'existing_land_inputs': records,
              'vertices': len(points), 'faces': len(faces), 'parts': parts, 'originally_open_source_edge_m': recorded_m,
              'source_edge_remaining_exposed_m': sum(row['uncovered_edge_m'] for row in parts),
              'projected_area_outside_supported_restored_land_m2': total.difference(support.intersection(restored)).area,
              'projected_overlap_with_prior_shallow_guard_m2': total.intersection(old_guard).area,
              'projected_overlap_with_retained_land_m2': total.intersection(other).area,
              'nearest_preserved_land_to_land_passage': passage,
              'known_separate_uncollided_shallow_join_m': declared['west_bed_join_uncollided_m'],
              'inputs': [east.source_record(path) for path in
                         (profile, base_audit_path, restored_path, retained_bed_path, floor_path, old_guard_path, old_audit_path)],
              'limitations': 'Temporary, perceptible water-entry limit on the five tested native-land edges. No seabed or terrain is authored. Adjacent older coast remains open outside this repair and there is no recovery or swimming. Unreal sweeps and save/reload still required.'}
    return points, faces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pawn-profile', type=Path, default=wading.PROFILE, help='Measured disposable PIE pawn/ocean JSON')
    parser.add_argument('--write', action='store_true', help='Write the geometry after every numerical guard passes')
    args = parser.parse_args()
    if args.write and OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    points, faces, report = analyze(args.pawn_profile.resolve())
    report['geometry_generated'] = args.write
    if args.write:
        OUTPUT.mkdir()
        with (OUTPUT / 'west_source_edge_guard.obj').open('x', encoding='ascii', newline='\n') as stream:
            stream.write('# Temporary hidden west source-edge boundary. Local metres. Closed ribbons.\n')
            np.savetxt(stream, points, fmt='v %.6f %.6f %.6f')
            np.savetxt(stream, faces + 1, fmt='f %d %d %d')
        with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
