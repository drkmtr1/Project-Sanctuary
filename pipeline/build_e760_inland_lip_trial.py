"""Soften the fine-land cliff lip behind the continuous E760 seabed seam.

Only fine-land heights inside the bounded trial window may change. The actual
waterline perimeter, mesh layout, and contacts with other actors are fixed.
The displacement cap limits how much this artistic regrade can soften the lip.
"""

import argparse
import hashlib
import json

import numpy as np
import shapely

from audit_open_shore_topology import contact
from build_lanikai_route_bed_replacement import (
    MAX_GRADE, PRECISION_M, TOLERANCE_M, V46_SURFACES, boundary_segments, coast,
    sample_triangles,
)
from build_open_shore_connector_trial import changed_joins
from build_open_shore_continuous_trial import OUTPUT as CONTINUOUS
from build_open_shore_land_regrade_trial import MAX_EDIT_M, mesh_edges
from build_open_shore_strip_trial import local_subset


INPUT = CONTINUOUS.with_name(CONTINUOUS.name + '_coupled')
OUTPUT = coast.DERIVED / 'noaa_e760_inland_lip_trial'
DEEP_OUTPUT = OUTPUT.with_name(OUTPUT.name + '_deep')
LABEL = 'SM_Coast_1m_Provisional'
LO = np.array([747., -166.])
HI = np.array([769., -142.])
LIP_WIDTH_M = 6.0
DEEP_LIP_WIDTH_M = 9.0
DEEP_MAX_LOWERING_M = 1.2
OUTER_TAPER_M = 4.0
SLOPE_TOLERANCE = 0.00015


def gradients(triangles):
    matrix = np.linalg.inv(triangles[:, 1:, :2] - triangles[:, :1, :2])
    return matrix @ np.array([[-1., 1., 0.], [-1., 0., 1.]])


def project_heights(current, target, lower, editable, faces, op, limits):
    """Keep face slopes within their limits while seeking the softened profile."""
    proposed = target.copy()
    mobility = np.where(editable[faces][:, None, :], op, 0)
    for iteration in range(5000):
        vectors = np.einsum('fij,fj->fi', op, proposed[faces])
        grades = np.linalg.norm(vectors, axis=1)
        excess = grades - limits
        if excess.max() < SLOPE_TOLERANCE / 2:
            return proposed, iteration
        bad = excess > 0
        response = np.einsum('fij,fi->fj', mobility[bad], vectors[bad] / grades[bad, None])
        power = np.square(response).sum(axis=1)
        if ((power < 1e-14) & (excess[bad] > SLOPE_TOLERANCE / 2)).any():
            raise RuntimeError('A protected face prevents the bounded lip repair')
        adjustment = -response * (excess[bad] / np.maximum(power, 1e-14))[:, None]
        indices = faces[bad].ravel()
        totals = np.bincount(indices, weights=adjustment.ravel(), minlength=len(proposed))
        weights = np.bincount(indices, weights=(response != 0).ravel(), minlength=len(proposed))
        proposed[editable] = np.clip(proposed[editable] + totals[editable] / np.maximum(weights[editable], 1),
                                     lower[editable], current[editable])
    raise RuntimeError(f'No bounded lip profile converged. Grade excess is {excess.max():.6f}')


def face_normals_xyz(triangles):
    normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    return normal * (np.sign(normal[:, 2]) / np.linalg.norm(normal, axis=1))[:, None]


def rim_angles(before, after, bed, clip):
    land_faces = shapely.polygons(before[:, :, :2])
    bed_faces = shapely.polygons(bed[:, :, :2])
    a, b = shapely.STRtree(bed_faces).query(land_faces, predicate='intersects')
    overlap = shapely.intersection(shapely.boundary(land_faces[a]), shapely.boundary(bed_faces[b]),
                                   grid_size=PRECISION_M)
    accepted = shapely.length(shapely.intersection(overlap, clip)) > 0.01
    a, b = a[accepted], b[accepted]
    if not len(a):
        raise RuntimeError('No paired land and bed faces found at the E760 seam')
    pre, post, water = map(face_normals_xyz, (before[a], after[a], bed[b]))
    old = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', pre, water), -1, 1)))
    new = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', post, water), -1, 1)))
    changed = np.any(np.abs(pre - post) > PRECISION_M, axis=1)
    return {'paired_faces': len(a), 'changed_pairs': int(changed.sum()),
            'median_angle_degrees_before_after': [float(np.median(old)), float(np.median(new))],
            'p90_angle_degrees_before_after': [float(np.percentile(old, 90)), float(np.percentile(new, 90))],
            'maximum_angle_degrees_before_after': [float(old.max()), float(new.max())],
            'maximum_angle_improvement_for_any_pair_degrees': float((old - new).max()),
            'maximum_angle_increase_for_any_pair_degrees': float((new - old).max())}


def source_record(path):
    with path.open('rb') as stream:
        return {'path': path.relative_to(coast.ROOT).as_posix(),
                'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}


def analyze(deep=False):
    source = coast.DERIVED / V46_SURFACES[LABEL]
    land_path, bed_path = INPUT / 'coast_1m_inset.obj', INPUT / 'continuous_bed.obj'
    original, original_faces = coast.read_mesh(source)
    before, faces = coast.read_mesh(land_path)
    if not np.array_equal(original_faces, faces) or not np.array_equal(original[:, :2], before[:, :2]):
        raise RuntimeError('The candidate fine-land mesh does not match the original topology')
    bed_v, bed_f = coast.read_mesh(bed_path)
    bed = bed_v[bed_f]
    bed = bed[local_subset(bed, LO, HI, 3)]
    visible = local_subset(before[faces], LO, HI, 3)
    fine = before[faces[visible]]
    fine_outline, bed_outline = (shapely.union_all(shapely.polygons(x[:, :, :2]), grid_size=PRECISION_M)
                                 for x in (fine, bed))
    clip = shapely.box(*LO, *HI)
    rim = contact(contact(fine_outline.boundary, bed_outline.boundary), clip)
    coast.LO, coast.HI = map(np.asarray, (np.floor(LO).astype(int), np.ceil(HI).astype(int)))
    ground = {name: coast.local_faces([coast.DERIVED / relative], 6) for name, relative in V46_SURFACES.items()
              if name != LABEL and coast.DERIVED / relative != coast.BED}
    other = shapely.union_all(shapely.polygons(np.concatenate(list(ground.values()))[:, :, :2]),
                              grid_size=PRECISION_M)
    xy = before[:, :2]
    window = shapely.covers(clip, shapely.points(xy))
    distances = np.full(len(xy), np.inf)
    distances[window] = shapely.distance(shapely.points(xy[window]), rim)
    width = DEEP_LIP_WIDTH_M if deep else LIP_WIDTH_M
    cap = DEEP_MAX_LOWERING_M if deep else MAX_EDIT_M
    editable = window & (distances <= width)
    edges, counts = mesh_edges(faces)
    editable[edges[counts == 1]] = False
    editable[shapely.distance(shapely.points(xy), other) <= TOLERANCE_M] = False
    in_window = np.flatnonzero(editable)
    if not len(in_window):
        raise RuntimeError('No interior fine-land vertices are eligible for smoothing')
    edge = boundary_segments(fine, fine_outline)
    matched = shapely.length(shapely.intersection(shapely.linestrings(edge[:, :, :2]), rim,
                                                   grid_size=PRECISION_M)) > TOLERANCE_M
    if not matched.any():
        raise RuntimeError('Cannot recover the protected fine-land rim')
    across, levels = coast.project_to_edges(xy[in_window], edge[matched])
    base = levels[np.arange(len(in_window)), across.argmin(axis=1)]
    boundary_distance = shapely.distance(shapely.points(xy[in_window]), clip.boundary)
    height_target = base + MAX_GRADE * distances[in_window]
    distance_inland = distances[in_window]
    # In the deeper trial, support the first 2 m of the cliff lip and then
    # taper its correction into the original inland slope over another 7 m.
    cross_weight = 1 - coast.smoothstep(np.maximum(distance_inland - 2, 0) / (width - 2)) if deep else (
        1 - coast.smoothstep(distance_inland / width)
    )
    weight = cross_weight * coast.smoothstep(boundary_distance / OUTER_TAPER_M)
    current = before[:, 2]
    lowest = current - cap
    if not deep:
        lowest = np.maximum(lowest, original[:, 2] - cap)
    target = current.copy()
    target[in_window] -= np.maximum(current[in_window] - height_target, 0) * weight
    target[in_window] = np.maximum(target[in_window], lowest[in_window])
    touched = editable[faces].any(axis=1)
    candidates = faces[touched]
    op = gradients(before[candidates])
    grades0 = np.linalg.norm(np.einsum('fij,fj->fi', op, current[candidates]), axis=1)
    limits = np.maximum(grades0, MAX_GRADE - SLOPE_TOLERANCE)
    z, iterations = project_heights(current, target, lowest, editable, candidates, op, limits)
    after = before.copy()
    after[:, 2] = np.round(z, 6)
    delta = after[:, 2] - current
    changed = np.abs(delta) > PRECISION_M
    if not changed.any() or np.abs(delta[~editable]).max() > PRECISION_M:
        raise RuntimeError('The trial did not move an interior lip or violated a protected point')
    if (-delta[changed]).max() > cap + PRECISION_M:
        raise RuntimeError('The trial exceeds its allowed displacement from the prior continuous terrain')
    if not deep and np.abs(after[changed, 2] - original[changed, 2]).max() > cap + PRECISION_M:
        raise RuntimeError('The original trial exceeds its source-height displacement cap')
    grades1 = np.linalg.norm(np.einsum('fij,fj->fi', op, after[candidates, 2]), axis=1)
    if ((grades0 <= MAX_GRADE) & (grades1 > MAX_GRADE)).any() or (
        (grades1 - grades0)[grades0 > MAX_GRADE] > SLOPE_TOLERANCE
    ).any():
        raise RuntimeError('The trial would introduce or worsen a steep adjacent land face')
    changing = (delta[faces] != 0).any(axis=1)
    changed_xy = shapely.union_all(shapely.polygons(before[faces[changing], :2]), grid_size=PRECISION_M)
    joins = changed_joins(changed_xy, before[faces[changing]], after[faces[changing]], ground, LABEL)
    sample_xy = np.unique(shapely.get_coordinates(shapely.segmentize(rim, 0.125)), axis=0)
    source_z = sample_triangles(fine, sample_xy, tolerance=2 * PRECISION_M)
    result_z = sample_triangles(after[faces[visible]], sample_xy, tolerance=2 * PRECISION_M)
    if not np.isfinite(np.column_stack((source_z, result_z))).all() or np.abs(source_z - result_z).max() > PRECISION_M:
        raise RuntimeError('The trial moves the existing continuous-bed contact line')
    normal_change = rim_angles(fine, after[faces[visible]], bed, clip)
    if normal_change['changed_pairs'] == 0 or normal_change['maximum_angle_improvement_for_any_pair_degrees'] < 1:
        raise RuntimeError('The bounded regrade does not meaningfully soften any matched rim face')
    report = {'source': source_record(source), 'fine_candidate': source_record(land_path),
              'bed_candidate': source_record(bed_path), 'window_east_north_m': [*LO, *HI],
              'max_edit_m': cap, 'edit_reference': 'prior continuous terrain' if deep else 'original and continuous terrain',
              'inland_taper_width_m': width, 'shifted_vertices': int(changed.sum()),
              'changed_faces': int(changing.sum()), 'max_additional_lowering_m': float(-delta.min()),
              'max_abs_changed_vertex_shift_from_original_m': float(np.abs(after[changed, 2] - original[changed, 2]).max()),
              'max_protected_shift_m': float(np.abs(delta[~editable]).max()), 'new_steep_faces': 0,
              'considered_face_grade_peak_before_after': [float(grades0.max()), float(grades1.max())],
              'bed_join_samples': len(sample_xy), 'max_bed_seam_position_shift_m': float(np.abs(source_z - result_z).max()),
              'retained_actor_joins': joins, 'rim_normal_change': normal_change,
              'projection_iterations': iterations,
              'limitations': ('Artistic approximation along one existing cliff lip. The displacement cap '
                              'preserves part of the source slope. Unreal shadow and gameplay testing remains.')}
    return after, faces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deep', action='store_true', help='Use a 1.2 m artistic adjustment and a longer inland taper.')
    args = parser.parse_args()
    output = DEEP_OUTPUT if args.deep else OUTPUT
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    xyz, faces, audit = analyze(args.deep)
    output.mkdir()
    with (output / 'coast_1m_inset.obj').open('x', encoding='ascii', newline='\n') as obj:
        obj.write('# Local easting, northing and height in meters. Provisional inland lip trial.\n')
        np.savetxt(obj, xyz, fmt='v %.6f %.6f %.6f')
        np.savetxt(obj, faces + 1, fmt='f %d %d %d')
    with (output / 'audit.json').open('x', encoding='utf-8') as stream:
        json.dump(audit, stream, indent=2)
        stream.write('\n')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
