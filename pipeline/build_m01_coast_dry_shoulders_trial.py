"""Try conservative shoulder blends at separated audited sites without changing the saved coast."""

import argparse
import json

import numpy as np
import shapely

import audit_m01_coast_dry_shoulders as audit
from build_lanikai_shore_smooth_experiment import write_mesh


local = audit.local_trial
terrain = audit.terrain
DESTINATION = audit.route.DERIVED / 'noaa_m01_coast_dry_shoulders_trial'
MIN_WATERLINE_OFFSET_M = 6.
MIN_TARGET_REDUCTION = .035
MIN_CLUSTER_SEPARATION_M = 35.
MAX_TRIAL_SITES = 3


def fit_site(data, protection, seeds):
    xyz, faces = data['xyz'], data['faces']
    distances = np.linalg.norm(xyz[:, None, :2] - xyz[faces[seeds], :2].mean(axis=1)[None], axis=2).min(axis=1)
    movable = (distances < local.EDIT_RADIUS_M) & ~protection['protected_vertices']
    incident = movable[faces].any(axis=1)
    if not incident.any() or protection['protected_faces'][incident].any():
        return None
    needed, local_faces = np.unique(faces[incident], return_inverse=True)
    local_faces = local_faces.reshape(-1, 3)
    positions = xyz[needed]
    z = positions[:, 2]
    native = terrain.native_heights(data['grid'], data['complete'], data['transform'], positions[:, :2])
    if np.any(native < audit.CREST_M):
        return None
    residual_cap = np.maximum(np.abs(z - native), local.MAX_NEW_SOURCE_DELTA_M) + 1e-8
    low = np.maximum(z - local.MAX_DELTA_M, native - residual_cap)
    high = np.minimum(z + local.MAX_DELTA_M, native + residual_cap)
    links, _ = local.mesh_edges(local_faces)
    ii, jj = links.ravel(), links[:, ::-1].ravel()
    weight = 1. / np.linalg.norm(positions[ii, :2] - positions[jj, :2], axis=1)
    neighbor = np.bincount(ii, weights=weight * z[jj], minlength=len(z)) / np.bincount(ii, weights=weight, minlength=len(z))
    taper = np.clip(1. - np.square(distances[needed] / local.EDIT_RADIUS_M), 0., 1.)
    sample_target = z + .55 * taper * (neighbor - z)
    editable = movable[needed]
    target = np.where(editable, np.clip(sample_target, low, high), z)
    old_grade = protection['grades'][incident]
    ceilings = np.maximum(old_grade, local.WALK_LIMIT - .003)
    fit, solver = terrain.solve_grade_closure(target, np.where(editable, low, z), np.where(editable, high, z), local_faces,
                                               terrain.gradients(positions[local_faces]), ceilings)
    if fit is None:
        return None
    fit = np.round(fit, 3)
    fitted = positions.copy()
    fitted[:, 2] = fit
    delta = np.abs(fit - z)
    final_grade = terrain.face_grades(fitted[local_faces])
    seed_lookup = np.isin(np.flatnonzero(incident), seeds)
    if (not seed_lookup.any() or not np.any(delta > 0.) or np.any(delta[~editable] != 0.)
            or delta.max() > local.MAX_DELTA_M + 1e-6 or np.any(np.abs(fit - native) > residual_cap + .001)
            or fitted[:, 2].min() < local.DRY_MINIMUM_M
            or np.any((old_grade <= local.WALK_LIMIT) & (final_grade > local.WALK_LIMIT))
            or np.any(final_grade > ceilings + .002)):
        return None
    before, after = (grade[seed_lookup] for grade in (old_grade, final_grade))
    if np.any(after > before) or float(np.mean(before - after)) < MIN_TARGET_REDUCTION:
        return None
    seed_xyz = xyz[faces[seeds], :2].mean(axis=(0, 1))
    return {'vertices': needed[delta > 0.], 'heights': fit[delta > 0.], 'center': seed_xyz,
            'target_face_indices': seeds.tolist(), 'grade_reduction': float(np.mean(before - after)),
            'target_grades_before': before.tolist(), 'target_grades_after': after.tolist(),
            'seed_east_north_m': seed_xyz.tolist(), 'maximum_abs_height_change_m': float(delta.max()),
            'iterations': solver['projection_iterations']}


def analyze():
    report, data, protected = audit.analyze()
    nominations = {row['face_index']: row for row in report['face_samples']}
    considered = []
    acceptable = []
    for group in report['strong_groups']:
        seeds = np.asarray([index for index in group['eligible_face_indices']
                            if nominations[index]['distance_to_nominal_waterline_m'] >= MIN_WATERLINE_OFFSET_M], dtype=int)
        if len(seeds):
            candidate = fit_site(data, protected, seeds)
            considered.extend(seeds.tolist())
            if candidate:
                acceptable.append(candidate)
    if not acceptable:
        raise RuntimeError('No spatially bounded correction met the numerical guards')
    acceptable.sort(key=lambda item: -item['grade_reduction'])
    selected = []
    for candidate in acceptable:
        if all(np.linalg.norm(candidate['center'] - other['center']) >= MIN_CLUSTER_SEPARATION_M for other in selected):
            selected.append(candidate)
        if len(selected) == MAX_TRIAL_SITES:
            break
    xyz, faces = data['xyz'], data['faces']
    answer = xyz.copy()
    for site in selected:
        answer[site['vertices'], 2] = site['heights']
    changed = np.abs(answer[:, 2] - xyz[:, 2]) > 1e-6
    incident = changed[faces].any(axis=1)
    changed_polygons = protected['polygons'][incident]
    shape = shapely.union_all(changed_polygons)
    old = protected['grades'][incident]
    new = terrain.face_grades(answer[faces[incident]])
    before, after = (local.face_angular_jumps(vertices, faces, incident) for vertices in (xyz, answer))
    if (not changed.any() or protected['protected_vertices'][changed].any() or data['earlier_changed'][changed].any()
            or shapely.dwithin(shape, data['constraints'], .099) or shapely.dwithin(shape, data['corridor'], .099)
            or shapely.area(shapely.difference(shape, data['support'].buffer(2. * terrain.PRECISION_M))) > 1e-7
            or np.any((old <= local.WALK_LIMIT) & (new > local.WALK_LIMIT))
            or after['mean_deg'] >= before['mean_deg']):
        raise RuntimeError('The combined set violates an independent coast-scale protection guard')
    stats = [{k: v for k, v in row.items() if k not in ('vertices', 'heights', 'center')} for row in selected]
    return answer, faces, {'status': 'passed numerical guards', 'scope': 'separate sampled shoulder sites only',
                           'map_sha256': report['map_sha256'], 'input_mesh': report['installed_mesh'],
                           'candidate_mesh_face_count': len(faces), 'candidate_mesh_vertices': len(xyz),
                           'audit_screening_faces_considered': considered, 'accepted_independent_fits': len(acceptable),
                           'local_grade_samples': stats, 'edited_vertices': int(changed.sum()),
                           'edited_faces': int(incident.sum()), 'edited_plan_area_m2': float(shapely.area(shape)),
                           'bbox_east_north_m': shape.bounds, 'minimum_nominal_waterline_seed_offset_m': MIN_WATERLINE_OFFSET_M,
                           'maximum_abs_height_change_m': float(np.abs(answer[:, 2] - xyz[:, 2]).max()),
                           'minimum_touched_dry_height_m': float(answer[faces[incident], 2].min()),
                           'touches_protected_or_prior_trial_vertices': False, 'touches_certified_route': False,
                           'introduces_new_faces_over_walk_limit': False, 'edge_normal_angle_before_after': [before, after],
                           'limitations': 'This sparse numerical test preserves genuine source steep terrain, prior trial changes, '
                                          'topology, project water level and the certified route. No datum alignment or visual promotion.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Export only into the independent new trial folder')
    args = parser.parse_args()
    points, faces, report = analyze()
    if args.write:
        DESTINATION.mkdir()
        mesh = DESTINATION / 'shore_1m.obj'
        write_mesh(mesh, points, faces)
        saved, saved_faces = terrain.coast.read_mesh(mesh)
        if not np.array_equal(points, saved) or not np.array_equal(faces, saved_faces):
            raise RuntimeError('Saved mesh differs from the guarded candidate')
        report['output'] = terrain.source_record(mesh)
        (DESTINATION / 'audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
