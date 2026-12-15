"""Automatically test tapered land-side regrades along the continuous E760 bed.

Regions are selected from actual steep land faces attached to the bed. Each
region has independent slope and displacement checks. The accepted trial is
an artistic approximation, with the source footprints and all joins fixed.
"""

import argparse
import hashlib
import heapq
import json

import numpy as np
import shapely

from audit_open_shore_topology import contact, linear
import build_e760_inland_lip_trial as e760
from build_e760_inland_lip_trial import INPUT, gradients, project_heights
from build_lanikai_route_bed_replacement import MAX_GRADE, PRECISION_M, TOLERANCE_M, V46_SURFACES, coast, sample_triangles
from build_lanikai_shore_smooth_experiment import WATER_Z_M
from build_open_shore_land_regrade_trial import mesh_edges


OUTPUT = coast.DERIVED / 'noaa_continuous_coast_walkable_lips_trial'
COMBINED_OUTPUT = OUTPUT.with_name(OUTPUT.name + '_combined')
FINE = 'SM_Coast_1m_Provisional'
APRON_WIDTH_M = 9.0
CORE_WIDTH_M = 2.75
MAX_ORIGINAL_DISPLACEMENT_M = 3.0
SOLVE_MARGIN = 0.0002


def footprint(triangles):
    return shapely.union_all(shapely.polygons(triangles[:, :, :2]), grid_size=PRECISION_M)


def shore_contacts(xyz, faces, bed_polys):
    polys = shapely.polygons(xyz[faces, :2])
    i, j = shapely.STRtree(bed_polys).query(polys, predicate='intersects')
    seams = shapely.intersection(shapely.boundary(polys[i]), shapely.boundary(bed_polys[j]), grid_size=PRECISION_M)
    keep = shapely.length(seams) > TOLERANCE_M
    return i[keep], seams[keep]


def attachment_height(shore, xyz, faces, xy):
    # This source is an existing triangle surface with finite regular coordinates.
    values = sample_triangles(xyz[faces], xy, tolerance=2 * PRECISION_M)
    if not np.isfinite(values).all():
        raise RuntimeError(f'Missing original profile along {shore.length:.2f} m of shore')
    return values


def allowable_core_heights(xy, triangulation, upper, lower):
    """Prove a necessary grade bound along every connected edge path."""
    edges, _ = mesh_edges(triangulation)
    cost = MAX_GRADE * np.linalg.norm(xy[edges[:, 1]] - xy[edges[:, 0]], axis=1)
    graph = [[] for _ in xy]
    for (a, b), length in zip(edges, cost):
        graph[a].append((b, length))
        graph[b].append((a, length))
    ceiling = upper.copy()
    via = np.arange(len(xy))
    heap = [(upper[i], i) for i in np.unique(triangulation)]
    heapq.heapify(heap)
    while heap:
        level, current = heapq.heappop(heap)
        if level != ceiling[current]:
            continue
        for neigh, length in graph[current]:
            new = level + length
            if new < ceiling[neigh]:
                ceiling[neigh], via[neigh] = new, via[current]
                heapq.heappush(heap, (new, neigh))
    conflicts = lower - ceiling
    if conflicts.max(initial=0) > TOLERANCE_M:
        j = int(conflicts.argmax())
        origin = int(via[j])
        raise RuntimeError(f'Grade path exceeds the displacement or fixed-edge budget by {conflicts[j]:.3f} m '
                           f'between {xy[origin].tolist()} and {xy[j].tolist()}')
    return np.maximum(ceiling, lower)


def faces_dry_area(triangles):
    """Exact horizontal area above the provisional water plane."""
    a, b = np.moveaxis(triangles[:, 1:, :2] - triangles[:, :1, :2], 1, 0)
    area = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
    z = triangles[:, :, 2] - WATER_Z_M
    sorted_z = np.sort(z, axis=1)
    low, middle, high = sorted_z.T
    fraction = np.where(low >= 0, 1.0, 0.0)
    one = (middle < 0) & (high > 0)
    two = (low < 0) & (middle >= 0)
    fraction[one] = (high[one] ** 2) / ((high[one] - low[one]) * (high[one] - middle[one]))
    fraction[two] = 1 - (low[two] ** 2) / ((high[two] - low[two]) * (middle[two] - low[two]))
    return area * fraction


def slope(xyz, faces):
    op = gradients(xyz[faces])
    return np.linalg.norm(np.einsum('fij,fj->fi', op, xyz[faces, 2]), axis=1)


def check_region(region, region_shore, current, original, faces, fixed):
    xy = current[:, :2]
    active = shapely.covers(region, shapely.points(xy)) & ~fixed
    if not active.any():
        raise RuntimeError('Every source vertex in the region is protected')
    affected = active[faces].any(axis=1)
    selected = np.flatnonzero(affected)
    trial_faces = faces[selected]
    used, index = np.unique(trial_faces, return_inverse=True)
    local_faces = index.reshape(-1, 3)
    points = current[used, :2]
    points_geo = shapely.points(points)
    editable = active[used]
    base = current[used, 2]
    low = np.where(editable, np.minimum(base, original[used, 2] - MAX_ORIGINAL_DISPLACEMENT_M), base)
    op = gradients(current[trial_faces])
    slopes = np.linalg.norm(np.einsum('fij,fj->fi', op, base[local_faces]), axis=1)
    face_dist = shapely.distance(shapely.points(points[local_faces].mean(axis=1)), region_shore)
    core = face_dist <= CORE_WIDTH_M
    if not core.any():
        raise RuntimeError('No editable faces touch the shore-facing core')
    ceiling = allowable_core_heights(points, local_faces[core], base, low)
    point_dist = shapely.distance(points_geo, region_shore)
    nearest = shapely.shortest_line(points_geo, region_shore)
    nearest_xy = shapely.get_coordinates(nearest).reshape(-1, 2, 2)[:, 1]
    profile = attachment_height(region_shore, current, faces, nearest_xy)
    # An interior falloff keeps the regrade out of the unselected headland.
    taper = 1 - coast.smoothstep(np.maximum(point_dist - CORE_WIDTH_M, 0) / (APRON_WIDTH_M - CORE_WIDTH_M))
    toward = base - np.maximum(base - profile - MAX_GRADE * point_dist, 0) * taper
    target = np.where(editable, np.clip(np.minimum(toward, ceiling), low, base), base)
    # Steep existing terrain outside the core must stay no steeper. Safe
    # neighbors must remain below the original 50 percent guard.
    limit = np.where(core, MAX_GRADE - SOLVE_MARGIN, np.maximum(slopes, MAX_GRADE - SOLVE_MARGIN))
    fitted, iterations = project_heights(base, target, low, editable, local_faces, op, limit)
    fitted = np.round(fitted, 6)
    final_grade = np.linalg.norm(np.einsum('fij,fj->fi', op, fitted[local_faces]), axis=1)
    new_steep = (slopes <= MAX_GRADE) & (final_grade > MAX_GRADE)
    if new_steep.any() or (final_grade[core] > MAX_GRADE).any() or (
        final_grade[~core] - slopes[~core] > SOLVE_MARGIN
    )[slopes[~core] > MAX_GRADE].any():
        raise RuntimeError('Final regrade creates or worsens a noncore steep face, or leaves a steep core face')
    if np.abs(fitted[~editable] - base[~editable]).max(initial=0) > PRECISION_M:
        raise RuntimeError('Final profile moves a protected source point')
    moved = np.abs(fitted - base) > PRECISION_M
    if not moved.any():
        raise RuntimeError('Region makes no meaningful land edit')
    xyz = current.copy()
    xyz[used, 2] = fitted
    new_dry = float(faces_dry_area(xyz[trial_faces]).sum())
    old_dry = float(faces_dry_area(current[trial_faces]).sum())
    result = {'core_faces': int(core.sum()), 'regraded_vertices': int(moved.sum()),
              'core_grade_peak_before_after': [float(slopes[core].max()), float(final_grade[core].max())],
              'noncore_grade_peak_before_after': [float(slopes[~core].max(initial=0)),
                                                   float(final_grade[~core].max(initial=0))],
              'considered_faces': len(trial_faces), 'new_steep_faces': int(new_steep.sum()),
              'dry_to_wet_area_m2': old_dry - new_dry, 'projection_iterations': iterations}
    return xyz, result


def source_record(path):
    with path.open('rb') as stream:
        return {'path': path.relative_to(coast.ROOT).as_posix(),
                'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}


def protected_vertices(xyz, faces, shore, adjacent_paths, focus):
    """Lock the bed, open edges and all fine faces that overlap another actor."""
    lo, hi = np.asarray(focus.bounds).reshape(2, 2)
    coast.LO, coast.HI = np.floor(lo).astype(int), np.ceil(hi).astype(int)
    other = footprint(np.concatenate([coast.local_faces([path], 10) for path in adjacent_paths]))
    nearby = np.flatnonzero(shapely.intersects(shapely.polygons(xyz[faces, :2]), focus))
    overlay = shapely.area(shapely.intersection(shapely.polygons(xyz[faces[nearby], :2]), other))
    held = np.zeros(len(xyz), dtype=bool)
    edges, count = mesh_edges(faces)
    held[edges[count == 1]] = True
    held[faces[nearby[overlay > 1e-7]]] = True
    locations = shapely.points(xyz[:, :2])
    held[shapely.distance(locations, other) <= TOLERANCE_M] = True
    held[shapely.distance(locations, shore) <= TOLERANCE_M] = True
    return held


def combine_deep_profile(before, broad, faces, bed, shore, adjacent_paths, taper_area):
    """Fit the local E760 profile inside the already verified broad grade limits."""
    broad_path = OUTPUT / 'coast_1m_inset.obj'
    deep_path = e760.DEEP_OUTPUT / 'coast_1m_inset.obj'
    saved_broad, saved_broad_faces = coast.read_mesh(broad_path)
    if not np.array_equal(broad, saved_broad) or not np.array_equal(faces, saved_broad_faces):
        raise RuntimeError('The saved broad trial no longer matches its reproducible profile')
    deep, deep_faces = coast.read_mesh(deep_path)
    expected_deep, expected_faces, _ = e760.analyze(deep=True)
    if not np.array_equal(deep, expected_deep) or not np.array_equal(deep_faces, expected_faces):
        raise RuntimeError('The saved E760 deep trial no longer matches its reproducible profile')
    if not np.array_equal(broad[:, :2], deep[:, :2]) or not np.array_equal(faces, deep_faces):
        raise RuntimeError('The two verified meshes do not share the source topology')

    clip = shapely.box(*e760.LO, *e760.HI)
    held = protected_vertices(before, faces, shore, adjacent_paths, shapely.union(taper_area, clip))
    target = np.minimum(broad[:, 2], deep[:, 2])
    active = (broad[:, 2] - target > PRECISION_M) & ~held
    if not active.any():
        raise RuntimeError('No additional E760 treatment can preserve the protected joins')
    target = np.where(active, target, broad[:, 2])
    affected = active[faces].any(axis=1)
    selected = faces[affected]
    used, local = np.unique(selected, return_inverse=True)
    local = local.reshape(-1, 3)
    broad_grade = slope(broad, faces)
    limit = np.maximum(broad_grade[affected], MAX_GRADE - SOLVE_MARGIN)
    profile, iterations = project_heights(broad[used, 2], target[used], target[used], active[used],
                                          local, gradients(broad[selected]), limit)
    combined = broad.copy()
    combined[used, 2] = np.round(profile, 6)
    if not np.any(np.abs(combined[:, 2] - broad[:, 2]) > PRECISION_M):
        raise RuntimeError('The E760 profile produces no meaningful additions')
    if ((combined[:, 2] < target - PRECISION_M) | (combined[:, 2] > broad[:, 2] + PRECISION_M)).any():
        raise RuntimeError('The combined profile exceeds the verified range')
    combined_grade = slope(combined, faces)
    if ((broad_grade <= MAX_GRADE) & (combined_grade > MAX_GRADE)).any() or (
        (combined_grade - broad_grade)[broad_grade > MAX_GRADE] > SOLVE_MARGIN
    ).any():
        raise RuntimeError('The combined profile introduces or worsens a steep broad-trial face')
    held_shift = float(np.abs(combined[held, 2] - before[held, 2]).max(initial=0))
    if held_shift > PRECISION_M:
        raise RuntimeError('The combined profile changes a protected join')

    north = np.linspace(-158.11, -151.11, 15)
    route = np.column_stack((np.full(north.shape, 755.1), north))
    levels = [sample_triangles(vertices[faces], route, tolerance=2 * PRECISION_M)
              for vertices in (before, broad, combined)]
    if not np.isfinite(levels).all():
        raise RuntimeError('The fine mesh has incomplete coverage of the E755 navigation check')
    route_grades = [float(np.max(np.abs(np.diff(level)) / np.diff(north))) for level in levels]
    if route_grades[-1] > MAX_GRADE or route_grades[-1] > route_grades[1] + SOLVE_MARGIN:
        raise RuntimeError('The combined profile worsens the E755 route grade')
    rim = [e760.rim_angles(before[faces], vertices[faces], bed, clip) for vertices in (broad, deep, combined)]
    changed = np.abs(combined[:, 2] - broad[:, 2]) > PRECISION_M
    broad_changed = np.abs(broad[:, 2] - before[:, 2]) > PRECISION_M
    deep_changed = np.abs(deep[:, 2] - before[:, 2]) > PRECISION_M
    report = {'inputs': [source_record(path) for path in (broad_path, deep_path)],
              'source_delta_overlap_vertices': int((broad_changed & deep_changed).sum()),
              'source_delta_overlap_faces': int((broad_changed[faces].any(axis=1) &
                                                 deep_changed[faces].any(axis=1)).sum()),
              'changed_vertices_relative_to_broad': int(changed.sum()),
              'changed_faces_relative_to_broad': int(changed[faces].any(axis=1).sum()),
              'projection_iterations': iterations, 'new_steep_faces_relative_to_broad': 0,
              'protected_vertices': int(held.sum()), 'maximum_protected_vertex_shift_m': held_shift,
              'E760_rim_normal_p90_degrees_continuous_broad_deep_combined': [
                  rim[0]['p90_angle_degrees_before_after'][0],
                  *(comparison['p90_angle_degrees_before_after'][1] for comparison in rim)],
              'E755_1_route_north_bounds_m': [float(north[0]), float(north[-1])],
              'E755_1_route_step_m': 0.5,
              'E755_1_sampled_grade_continuous_broad_combined': route_grades,
              'route_limitation': 'Sampled terrain grade is not a test of player traversal or collision.'}
    return combined, report


def analyze(combine_deep=False):
    path = INPUT / 'coast_1m_inset.obj'
    source = coast.DERIVED / V46_SURFACES[FINE]
    bed_path = INPUT / 'continuous_bed.obj'
    before, faces = coast.read_mesh(path)
    original, original_faces = coast.read_mesh(source)
    if not np.array_equal(faces, original_faces) or not np.array_equal(before[:, :2], original[:, :2]):
        raise RuntimeError('The continuous fine coast does not match the original mesh layout')
    bed_xyz, bed_faces = coast.read_mesh(bed_path)
    bed = bed_xyz[bed_faces]
    bed_polys = shapely.polygons(bed[:, :, :2])
    shore_ids, pieces = shore_contacts(before, faces, bed_polys)
    shore = linear(shapely.union_all(pieces, grid_size=PRECISION_M))
    grades = slope(before, faces)
    steep = grades[shore_ids] > MAX_GRADE
    if not steep.any():
        raise RuntimeError('No steep inland contacts remain on the fine coast')
    flagged = linear(shapely.union_all(pieces[steep], grid_size=PRECISION_M))
    union = flagged.buffer(APRON_WIDTH_M)
    regions = sorted(coast.polygonal(union), key=lambda region: region.bounds)
    # Preserve overlaps, T joins, and all source open edges, even if a local
    # regrade spans an adjacent terrain actor.
    adjacent_paths = [INPUT / 'retained_bed.obj']
    for actor, relative in V46_SURFACES.items():
        original_path = coast.DERIVED / relative
        if actor == FINE or original_path == coast.BED:
            continue
        actor_path = INPUT / 'coast_5m_cutout.obj' if actor == 'SM_Beach_5m_Cutout' else original_path
        adjacent_paths.append(actor_path)
    held = protected_vertices(before, faces, shore, adjacent_paths, union)
    revised = before.copy()
    records = []

    def attempt(region_shore, region, method):
        nonlocal revised
        chosen_seams = shapely.length(shapely.intersection(pieces, region_shore, grid_size=PRECISION_M)) > TOLERANCE_M
        chosen_faces = shore_ids[chosen_seams]
        old_grade = slope(revised, faces[chosen_faces])
        item = {'method': method, 'bounds_east_north_m': region.bounds, 'target_shore_length_m': region_shore.length}
        if not (old_grade > MAX_GRADE).any():
            item.update({'disposition': 'already regraded'})
            records.append(item)
            return True
        try:
            candidate, details = check_region(region, region_shore, revised, original, faces, held)
            final_grade = slope(candidate, faces[chosen_faces])
            eliminated = (old_grade > MAX_GRADE) & (final_grade <= MAX_GRADE)
            if not eliminated.any():
                raise RuntimeError('No targeted steep rim face reached the grade limit')
            cleared = linear(shapely.union_all(pieces[chosen_seams][eliminated], grid_size=PRECISION_M))
        except RuntimeError as error:
            item.update({'disposition': 'retained source profile', 'reason': str(error)})
        else:
            revised = candidate
            item.update({'disposition': 'regraded', 'cleared_shore_length_m': cleared.length, **details})
        records.append(item)
        print(item['method'], item['disposition'], item['bounds_east_north_m'], item.get('reason', ''), flush=True)
        return item['disposition'] == 'regraded'

    for region in regions:
        region_shore = contact(flagged, region)
        if attempt(region_shore, region, 'connected taper group'):
            continue
        # Disconnected steep runs can share an apron. When a fixed target
        # blocks the combined solve, try each run with the same local taper.
        # Keep earlier successful face limits whenever two aprons interact.
        runs = sorted(shapely.get_parts(shapely.line_merge(region_shore)), key=lambda run: (-run.length, run.bounds))
        for run in runs:
            attempt(run, run.buffer(APRON_WIDTH_M), 'individual steep run')

    if combine_deep:
        revised, combination = combine_deep_profile(before, revised, faces, bed, shore, adjacent_paths, union)
    final_slope = slope(revised, faces)
    changed = np.abs(revised[:, 2] - before[:, 2]) > PRECISION_M
    changed_faces = changed[faces].any(axis=1)
    steep_before = grades > MAX_GRADE
    steep_after = final_slope > MAX_GRADE
    if ((~steep_before) & steep_after).any() or np.abs(revised[held, 2] - before[held, 2]).max(initial=0) > PRECISION_M:
        raise RuntimeError('Combined regions introduce a steep face or move a protected source vertex')
    worsening = np.maximum(final_slope - grades, 0)
    if worsening[steep_before].max(initial=0) > SOLVE_MARGIN:
        raise RuntimeError('Combined regions worsen a previously steep face')
    if np.abs(revised[changed, 2] - original[changed, 2]).max(initial=0) > MAX_ORIGINAL_DISPLACEMENT_M + PRECISION_M:
        raise RuntimeError('Combined edits exceed the original source-height displacement cap')
    if not np.array_equal(revised[:, :2], before[:, :2]):
        raise RuntimeError('Combined edits alter an original footprint')
    seam_xy = np.unique(shapely.get_coordinates(shapely.segmentize(shore, 0.125)), axis=0)
    old_joins = attachment_height(shore, before, faces, seam_xy)
    new_joins = attachment_height(shore, revised, faces, seam_xy)
    seam_error = np.abs(old_joins - new_joins).max(initial=0)
    if seam_error > PRECISION_M:
        raise RuntimeError('Combined edits move the exact bed seam')
    dry_before = faces_dry_area(before[faces[changed_faces]])
    dry_after = faces_dry_area(revised[faces[changed_faces]])
    dry_delta = dry_after - dry_before
    remaining_steep = steep_after[shore_ids]
    remaining = linear(shapely.union_all(pieces[remaining_steep], grid_size=PRECISION_M))
    report = {'inputs': [source_record(p) for p in (source, path, bed_path, *adjacent_paths)],
              'coastal_actor': FINE, 'artistic_taper_radius_m': APRON_WIDTH_M,
              'graded_core_width_m': CORE_WIDTH_M, 'source_height_cap_m': MAX_ORIGINAL_DISPLACEMENT_M,
              'approximate_water_plane_m': WATER_Z_M, 'region_status': records,
              'regraded_regions': sum(r['disposition'] == 'regraded' for r in records),
              'changed_vertices': int(changed.sum()), 'changed_faces': int(changed_faces.sum()),
              'source_relative_max_vertical_change_m': float(np.abs(revised[changed, 2] - original[changed, 2]).max(initial=0)),
              'dry_to_wet_area_m2': float(-dry_delta[dry_delta < 0].sum()),
              'wet_to_dry_area_m2': float(dry_delta[dry_delta > 0].sum()),
              'steep_faces_before_after': [int(steep_before.sum()), int(steep_after.sum())],
              'changed_faces_still_steep': int((changed_faces & steep_after).sum()),
              'newly_steep_faces': 0,
              'worsened_steep_faces': int((steep_before & (worsening > SOLVE_MARGIN)).sum()),
              'maximum_steep_face_grade_worsening': float(worsening[steep_before].max(initial=0)),
              'maximum_grade_before_after_all_fine_land': [float(grades.max()), float(final_slope.max())],
              'maximum_grade_before_after_at_bed_rim': [float(grades[shore_ids].max()),
                                                        float(final_slope[shore_ids].max())],
              'active_shore_grade_over_50_percent_length_before_after_m': [flagged.length, remaining.length],
              'remaining_steep_rim_sections': [{'length_m': float(part.length), 'bounds_east_north_m': part.bounds}
                  for part in shapely.get_parts(shapely.line_merge(remaining)) if part.length > PRECISION_M],
              'protected_vertices': int(held.sum()), 'bed_seam_samples': len(seam_xy),
              'max_change_in_bed_seam_height_m': float(seam_error),
              'limitations': ('An artistic regrade of a single continuous coastal actor. Core slope tests apply '
                              'only to accepted numerical regions. Dry areas use the provisional still-water '
                              'plane. Geographic shoreline and real Unreal traversal remain unverified.')}
    if combine_deep:
        report['coordinated_E760_profile'] = combination
    return revised, faces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--combine-deep', action='store_true',
                        help='Constrain the verified local E760 trial to the broad grade limits in a separate output.')
    args = parser.parse_args()
    output = COMBINED_OUTPUT if args.combine_deep else OUTPUT
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    xyz, faces, audit = analyze(combine_deep=args.combine_deep)
    if not audit['changed_vertices']:
        print(json.dumps(audit, indent=2))
        raise RuntimeError('No independently feasible region passed all terrain guards')
    output.mkdir()
    with (output / 'coast_1m_inset.obj').open('x', encoding='ascii', newline='\n') as obj:
        obj.write('# Local easting, northing and height in meters. Provisional inland coastal lip regrade.\n')
        np.savetxt(obj, xyz, fmt='v %.6f %.6f %.6f')
        np.savetxt(obj, faces + 1, fmt='f %d %d %d')
    with (output / 'audit.json').open('x', encoding='utf-8') as audit_file:
        json.dump(audit, audit_file, indent=2)
        audit_file.write('\n')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
