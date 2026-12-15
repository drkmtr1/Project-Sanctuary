"""Test a source-bounded dry-berm shoulder adjustment on the isolated candidate mesh."""

import argparse
import json

import numpy as np
import shapely

import audit_m01_beach_traverse as route
import audit_m01_dry_berm as sightlines
import build_e1045_inland_coverage_trial as terrain
from build_lanikai_shore_smooth_experiment import write_mesh
from build_open_shore_land_regrade_trial import mesh_edges


DESTINATION = route.DERIVED / 'noaa_m01_dry_berm_shoulder_trial'
ACTOR = 'SM_Shore_1m_Provisional'
ASSET = 'SM_SharedShoreBlendTrial'
MAX_DELTA_M = .15
MAX_NEW_SOURCE_DELTA_M = .15
DRY_MINIMUM_M = 1.50
WALK_LIMIT = np.tan(np.radians(44.7651))
EDIT_RADIUS_M = 3.6
GRADE_EPS = .0001


def face_angular_jumps(positions, faces, mask):
    edges = np.sort(np.concatenate((faces[:, :2], faces[:, 1:], faces[:, (0, 2)])), axis=1)
    owners = np.tile(np.arange(len(faces)), 3)
    _, inv, count = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    by_edge = np.argsort(inv, kind='stable')
    starts = np.r_[0, np.cumsum(count[:-1])][count == 2]
    pairs = owners[by_edge[starts[:, None] + np.arange(2)]]
    pairs = pairs[mask[pairs].any(axis=1)]
    triangles = positions[faces]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    pairs_of_normals = normals[pairs]
    angles = np.degrees(np.arccos(np.clip((pairs_of_normals[:, 0] * pairs_of_normals[:, 1]).sum(axis=1), -1., 1.)))
    return {'edges': len(angles), 'mean_deg': float(angles.mean()), 'p95_deg': float(np.percentile(angles, 95))}


def analyze():
    audits = json.loads((sightlines.REPORTS / 'm01-dry-berm-source-audit.json').read_text(encoding='utf-8'))
    if terrain.digest(route.MAP) != audits['map_sha256']:
        raise RuntimeError('Disposable map changed since the berm audit')
    source_mesh = route.RECEIVERS[ASSET]
    origin = next(item for item in audits['receiver_meshes'] if item['actor'] == ACTOR)
    if terrain.digest(source_mesh) != origin['sha256']:
        raise RuntimeError('Candidate shoreline OBJ changed since trace')
    # Select only the steep shoulders where the fine source is locally much gentler.
    seeds = np.asarray([item['east_north_z_m'][:2] for view in audits['views'].values() for item in view['rays']
                        if item.get('actor') == ACTOR and item['grade'] > WALK_LIMIT and item['native_grade'] < .55])
    if len(seeds) != 2:
        raise RuntimeError('Expected the two photographed, source-gentler shoulders')
    points, faces = terrain.coast.read_mesh(source_mesh)
    xy = points[:, :2]
    distances = np.min(np.linalg.norm(xy[:, None, :] - seeds[None], axis=2), axis=1)
    nearby = distances < EDIT_RADIUS_M
    incident_nearby = nearby[faces].any(axis=1)
    edges, counts = mesh_edges(faces)
    open_boundary = np.zeros(len(points), dtype=bool)
    open_boundary[edges[counts != 2]] = True
    search_bounds = tuple(np.r_[seeds.min(axis=0) - 6., seeds.max(axis=0) + 6.])
    search = shapely.box(*search_bounds)
    inventory = json.loads(route.INVENTORY.read_text(encoding='utf-8'))
    receivers, records, obstacles = route.active_receivers(search, inventory)
    others = [shapely.polygons(mesh[:, :, :2]) for label, mesh in receivers.items() if label != ACTOR]
    features = [box for _, box in obstacles]
    constraints = shapely.union_all(np.concatenate([*others, np.asarray(features, dtype=object)]), grid_size=terrain.PRECISION_M)
    no_cross = shapely.dwithin(shapely.points(xy[nearby]), constraints, .10)
    protected = open_boundary.copy()
    protected[nearby] |= no_cross
    corridor = shapely.LineString(json.loads(route.OUTPUT.read_text(encoding='utf-8'))['waypoints_east_north_m']).buffer(1.1)
    protected[nearby] |= shapely.dwithin(shapely.points(xy[nearby]), corridor, .10)
    grid, complete, local, support, native_provenance = terrain.read_native_source(search_bounds)
    local_faces = faces[incident_nearby]
    verified = shapely.covered_by(shapely.polygons(xy[local_faces]), support.buffer(2 * terrain.PRECISION_M))
    permitted = verified & (points[local_faces, 2].min(axis=1) >= DRY_MINIMUM_M + MAX_DELTA_M)
    protected[local_faces[~permitted]] = True
    can_adjust = nearby & ~protected
    incident = can_adjust[faces].any(axis=1)
    used, ids = np.unique(faces[incident], return_inverse=True)
    fit_faces = ids.reshape(-1, 3)
    fit_xyz = points[used]
    z = fit_xyz[:, 2]
    if not can_adjust.any() or len(used) == 0:
        raise RuntimeError('No eligible vertices remain after dry, seam and source protection')
    native_z = terrain.native_heights(grid, complete, local, fit_xyz[:, :2])
    source_cap = np.maximum(np.abs(z - native_z), MAX_NEW_SOURCE_DELTA_M) + 1e-8
    lower = np.maximum(z - MAX_DELTA_M, native_z - source_cap)
    upper = np.minimum(z + MAX_DELTA_M, native_z + source_cap)

    links, _ = mesh_edges(fit_faces)
    ii, jj = links.ravel(), links[:, ::-1].ravel()
    weights = 1. / np.linalg.norm(fit_xyz[ii, :2] - fit_xyz[jj, :2], axis=1)
    neighbor_mean = np.bincount(ii, weights=weights * z[jj], minlength=len(z)) / np.bincount(ii, weights=weights, minlength=len(z))
    taper = np.clip(1. - np.square(distances[used] / EDIT_RADIUS_M), 0., 1.)
    target = np.where(can_adjust[used], np.clip(z + .55 * taper * (neighbor_mean - z), lower, upper), z)
    old_grade = terrain.face_grades(fit_xyz[fit_faces])
    grade_limit = np.maximum(old_grade, WALK_LIMIT - .003)
    fit, verification = terrain.solve_grade_closure(target, np.where(can_adjust[used], lower, z),
        np.where(can_adjust[used], upper, z), fit_faces, terrain.gradients(fit_xyz[fit_faces]), grade_limit)
    if fit is None:
        raise RuntimeError(f'Source-bound shoulder solver rejected the trial: {verification}')
    output = points.copy()
    # The installed OBJ uses millimeter heights. The export uses this same precision.
    output[used, 2] = np.round(fit, 3)
    delta = np.abs(output[:, 2] - points[:, 2])
    changed = delta > 1e-6
    final_grade = terrain.face_grades(output[faces[incident]])
    dry_min = float(output[faces[incident], 2].min())
    changed_area = shapely.union_all(shapely.polygons(xy[faces[changed[faces].any(axis=1)]]))
    overlap = float(shapely.area(shapely.intersection(changed_area, constraints)))
    # Round-trip mesh precision is one millimeter. Allow at most 0.2 percentage points on the solver's grade ceiling.
    if (not changed.any() or np.any(changed & ~can_adjust) or np.any(delta > MAX_DELTA_M + 1e-6)
            or np.any(np.abs(output[used, 2] - native_z) > source_cap + .001)
            or dry_min < DRY_MINIMUM_M or overlap > 1e-7 or shapely.intersects(changed_area, corridor)
            or np.any((old_grade <= WALK_LIMIT) & (final_grade > WALK_LIMIT))
            or np.any(final_grade > grade_limit + .002)):
        raise RuntimeError('Rounded shoulder candidate violates source, grade, route, dry or overlap checks')
    before_angles, after_angles = (face_angular_jumps(vertices, faces, incident) for vertices in (points, output))
    if after_angles['mean_deg'] >= before_angles['mean_deg']:
        raise RuntimeError('The candidate does not reduce sampled face-to-face angular change')
    grade_samples = []
    for seed in seeds:
        reaches = shapely.dwithin(shapely.polygons(xy[faces[incident]]), shapely.Point(seed), 1.1)
        grade_samples.append({'seed_east_north_m': seed.tolist(), 'max_grade_before_after':
                              [float(g[reaches].max()) for g in (old_grade, final_grade)]})
    report = {'status': 'passed numerical guards', 'actor': ACTOR, 'asset': origin['asset'],
              'input_mesh': origin, 'map_sha256': audits['map_sha256'], 'height_limit_m': MAX_DELTA_M,
              'native_owner': native_provenance, 'other_receiver_meshes': [r for r in records if r['actor'] != ACTOR],
              'adjusted_vertices': int(changed.sum()), 'incident_faces': int(incident.sum()),
              'maximum_displacement_m': float(delta.max()), 'minimum_touched_height_m': dry_min,
              'shared_boundary_movement_m': float(delta[open_boundary].max(initial=0.)),
              'new_overlaps_m2': overlap, 'certified_route_intersects_changed_faces': False,
              'new_faces_above_walk_limit': 0, 'walk_limit_grade': float(WALK_LIMIT),
              'max_incident_grade_before_after': [float(old_grade.max()), float(final_grade.max())],
              'edge_normal_angle_before_after': [before_angles, after_angles], 'local_grade_samples': grade_samples,
              'bounds_east_north_m': changed_area.bounds, 'solver': verification,
              'limitations': 'The native steep dune remains. This is a bounded artistic shoulder blend of NOAA NAVD88 terrain, '
                             'with existing XY, topology, waterfront and certified route frozen. No vertical datum transform.'}
    return output, faces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Export into a fresh trial directory')
    args = parser.parse_args()
    points, faces, report = analyze()
    if args.write:
        DESTINATION.mkdir()
        output = DESTINATION / 'shore_1m.obj'
        write_mesh(output, points, faces)
        saved_points, saved_faces = terrain.coast.read_mesh(output)
        if not np.array_equal(points, saved_points) or not np.array_equal(faces, saved_faces):
            raise RuntimeError('Saved mesh differs from the guarded candidate')
        report['output'] = terrain.source_record(output)
        (DESTINATION / 'audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key not in
                      ('native_owner', 'other_receiver_meshes', 'input_mesh')}, indent=2))


if __name__ == '__main__':
    main()
