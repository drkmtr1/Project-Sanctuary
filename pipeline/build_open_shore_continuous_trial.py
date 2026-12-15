"""Trial a continuous E760 bed with the previously audited land-facing pockets.

The trial joins the rendered land and retained seabed without an easting cut.
It keeps the source eligibility threshold and permits only the geometrically
bounded land-facing apron. The interior branch stays outside this trial.
The NOAA vertical datums remain unaligned.
"""

import hashlib
import heapq
import json

import numpy as np
import shapely

from audit_open_shore_support import SCAN_HI, SCAN_LO, component_at_probe, source_nodes
from audit_open_shore_topology import (
    REPORT as TOPOLOGY_REPORT, contact, inspect_pockets, linear, polygonal, source_support,
)
from build_lanikai_route_bed_replacement import (
    MAX_GRADE, PRECISION_M, TOLERANCE_M, TRIAL_NAME, V46_SURFACES,
    audit_replacement_coverage, audit_retained_seam, boundary_segments, coast,
    face_normals, footprint_cells, mesh_arrays, project_land_profile,
    relax_interior_grades, sample_triangles, save_mesh,
)
from build_open_shore_land_regrade_trial import OUTPUT as REGRADED_LAND, TARGETS
from build_open_shore_strip_trial import assert_profile, local_subset


OUTPUT = coast.DERIVED / 'noaa_e760_open_shore_continuous_trial'
PRIOR = coast.DERIVED / (TRIAL_NAME + '_coast_gaps')
SHARED = coast.DERIVED / 'noaa_shared_shore_blend_coast_trial'
FAR_TOE = 'SM_E462_FarVisible'
BED_BLEND_RADIUS_M = 26.0
RIM_TOLERANCE_M = 0.002
MAX_BED_RELAXATION_M = 0.65


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_topology_inputs(report):
    for source in report['sources'].values():
        path = coast.ROOT / source['path']
        if digest(path) != source['sha256']:
            raise RuntimeError(f'The original topology source has changed: {path}')
    if report['shallow_source_node_ceiling_m'] != coast.MAX_SOURCE_HEIGHT_M:
        raise RuntimeError('The topology audit uses a different source eligibility threshold')


def variant_delta(path, xyz, faces):
    revised, layout = coast.read_mesh(path)
    if not np.array_equal(layout, faces) or not np.array_equal(revised[:, :2], xyz[:, :2]):
        raise RuntimeError(f'{path.name} changes the original land layout')
    return revised[:, 2] - xyz[:, 2]


def land_inputs(lower, upper, source_coast, source_fine, shared_fine, shared_toe):
    patches = {
        TARGETS[0]: [source_coast], TARGETS[1]: [source_fine, shared_fine], FAR_TOE: [shared_toe],
    }
    layers, composed, blend_audits = [], {}, {}
    for label, relative in V46_SURFACES.items():
        path = coast.DERIVED / relative
        if path == coast.BED:
            continue
        original, faces = coast.read_mesh(path)
        current = original.copy()
        deltas = [variant_delta(patch, original, faces) for patch in patches.get(label, ())]
        if deltas:
            altered = np.asarray(deltas) != 0
            changed = altered.any(axis=0)
            face_touch = altered[:, faces].any(axis=2)
            if (altered.sum(axis=0) > 1).any() or (face_touch.sum(axis=0) > 1).any():
                raise RuntimeError(f'{label} received overlapping land corrections')
            current[:, 2] += np.sum(deltas, axis=0)
            local_faces = faces[changed[faces].any(axis=1)]
            old = face_normals(original[:, :2], original[:, 2], local_faces)
            new = face_normals(current[:, :2], current[:, 2], local_faces)
            old_grade = np.linalg.norm(old[:, :2], axis=1) / np.abs(old[:, 2])
            new_grade = np.linalg.norm(new[:, :2], axis=1) / np.abs(new[:, 2])
            if ((old_grade <= MAX_GRADE) & (new_grade > MAX_GRADE)).any():
                raise RuntimeError(f'{label} introduced a steep land face after composing deltas')
            blend_audits[label] = {'modified_vertices': int(changed.sum()),
                                   'max_abs_displacement_m': float(np.max(np.abs(current[:, 2] - original[:, 2]))),
                                   'sources': [p.relative_to(coast.ROOT).as_posix() for p in patches[label]]}
            if label in TARGETS:
                composed[label] = (current, faces)
        triangles = current[faces]
        layers.append(triangles[local_subset(triangles, lower, upper, 12)])
    return np.concatenate(layers), composed, blend_audits


def approved_gap(finite_support, shallow, occupied, land, bed, scan, audited_apron):
    full_gap = component_at_probe(shapely.difference(finite_support, occupied, grid_size=PRECISION_M))
    base_gap = component_at_probe(shapely.difference(shallow, occupied, grid_size=PRECISION_M))
    apron = inspect_pockets(full_gap, base_gap, finite_support, land, bed, scan,
                            audited_apron['max_apron_distance_m'])
    def signature(records):
        return sorted((tuple(np.round(row['bounds_east_north_m'], 6)), round(row['area_m2'], 5),
                       row['classification']) for row in records['pockets'])

    if signature(apron) != signature(audited_apron):
        raise RuntimeError('The recomputed apron no longer matches the original topology audit')
    approved = {tuple(record['bounds_east_north_m']): record['area_m2'] for record in apron['pockets']
                if record['classification'] == 'bounded land-facing pocket'}
    pieces = coast.polygonal(shapely.difference(full_gap, base_gap, grid_size=PRECISION_M))
    pieces = [part for part in pieces if part.bounds in approved]
    pocket_area = sum(part.area for part in pieces)
    if len(pieces) != len(approved) or abs(pocket_area - audited_apron['accepted_pocket_area_m2']) > 1e-5:
        raise RuntimeError('Approved land-facing pockets are incomplete')
    pocket_union = shapely.union_all(pieces, grid_size=PRECISION_M)
    return shapely.union(base_gap, pocket_union, grid_size=PRECISION_M), pocket_union, apron


def resolve_steep_faces(points, faces, initial, reference, locked):
    """Project steep faces toward feasible grades while holding both rims."""
    corners = points[faces]
    operators = np.linalg.inv(corners[:, 1:] - corners[:, :1]) @ np.array([[-1, 1, 0], [-1, 0, 1]])
    gradient = np.einsum('fij,fj->fi', operators, initial[faces])
    bad = np.linalg.norm(gradient, axis=1) > MAX_GRADE
    if not bad.any():
        return initial, 0
    # Two fixed vertices on one edge can require a slope above the limit
    # regardless of how the remaining vertices or gradients are smoothed.
    barriers = []
    for pair in ((0, 1), (1, 2), (2, 0)):
        edges = faces[bad][:, pair]
        both = locked[edges].all(axis=1)
        run = np.linalg.norm(points[edges[:, 1]] - points[edges[:, 0]], axis=1)
        grade = np.abs(initial[edges[:, 1]] - initial[edges[:, 0]]) / run
        for edge, tilt in zip(edges[both & (grade > MAX_GRADE)], grade[both & (grade > MAX_GRADE)]):
            barriers.append((float(tilt), np.column_stack((points[edge], initial[edge])).tolist()))
    if barriers:
        peak, example = max(barriers, key=lambda hit: hit[0])
        raise RuntimeError(f'{len(barriers)} immovable face edges violate the grade limit. '
                           f'Peak grade {peak:.4f} at {example}. No output written.')

    edges = np.unique(np.sort(np.vstack((faces[:, :2], faces[:, 1:], faces[:, ::2])), axis=1), axis=0)
    weights = MAX_GRADE * np.linalg.norm(points[edges[:, 0]] - points[edges[:, 1]], axis=1)
    neighbors = [[] for _ in points]
    for (a, b), cost in zip(edges, weights):
        neighbors[a].append((b, cost))
        neighbors[b].append((a, cost))
    # A continuous profile with the requested grade cannot climb faster
    # than MAX_GRADE along any path through its connected mesh edges.
    ceiling = np.full(len(points), np.inf)
    ceiling[locked] = initial[locked]
    anchor = np.arange(len(points))
    queue = [(initial[i], i) for i in np.flatnonzero(locked)]
    heapq.heapify(queue)
    while queue:
        level, current = heapq.heappop(queue)
        if level != ceiling[current]:
            continue
        for adjacent, cost in neighbors[current]:
            proposal = level + cost
            if proposal < ceiling[adjacent]:
                anchor[adjacent] = anchor[current]
                ceiling[adjacent] = proposal
                heapq.heappush(queue, (proposal, adjacent))
    exceeds = np.where(locked, initial - ceiling, 0)
    if exceeds.max() > RIM_TOLERANCE_M:
        worst = int(exceeds.argmax())
        endpoints = [int(anchor[worst]), worst]
        evidence = np.column_stack((points[endpoints], initial[endpoints])).tolist()
        raise RuntimeError(f'{np.count_nonzero(exceeds > RIM_TOLERANCE_M)} fixed vertices require more '
                           f'than the allowed climb along mesh edges. At {evidence}, required rise exceeds '
                           f'the path bound by {exceeds[worst]:.4f} m. No output written.')

    active = np.zeros(len(points), dtype=bool)
    active[faces[bad]] = True
    for _ in range(4):
        active[faces[active[faces].any(axis=1)]] = True
    free = active & ~locked
    active_face = free[faces].any(axis=1)
    face_ids, operators = faces[active_face], operators[active_face]
    free_operator = np.where(free[face_ids][:, None, :], operators, 0)
    result = initial.copy()
    lower, upper = reference - MAX_BED_RELAXATION_M, reference + MAX_BED_RELAXATION_M
    for iteration in range(4500):
        gradient = np.einsum('fij,fj->fi', operators, result[face_ids])
        grades = np.linalg.norm(gradient, axis=1)
        if grades.max() < MAX_GRADE - 0.0002:
            return result, iteration
        bad = grades > MAX_GRADE - 0.001
        directions = gradient[bad] / grades[bad, None]
        derivative = np.einsum('fij,fi->fj', free_operator[bad], directions)
        norm = np.square(derivative).sum(axis=1)
        excess = grades[bad] - MAX_GRADE + 0.001
        update = -derivative * (excess / np.maximum(norm, 1e-14))[:, None]
        indices = face_ids[bad].ravel()
        totals = np.bincount(indices, weights=update.ravel(), minlength=len(points))
        weights = np.bincount(indices, weights=(derivative != 0).ravel(), minlength=len(points))
        result[free] = np.clip(result[free] + totals[free] / np.maximum(weights[free], 1), lower[free], upper[free])
    return result, iteration + 1


def solve_strip(points, faces, footprint, gap, ground, land, bed_near, bed_outline,
                fixed_bed, prior_rim, prior_faces, mouth, height, *, observe_constraints=None):
    points_geo = shapely.points(points)
    land_join = contact(gap.boundary, land.boundary)
    land_edges = boundary_segments(ground, land)
    lines = shapely.linestrings(land_edges[:, :, :2])
    seam = land_edges[shapely.length(shapely.intersection(lines, land_join, grid_size=PRECISION_M)) > TOLERANCE_M]
    bed_edges = boundary_segments(bed_near, bed_outline)
    bed_lines = shapely.linestrings(bed_edges[:, :, :2])
    near_sea = bed_edges[shapely.distance(bed_lines, gap) <= BED_BLEND_RADIUS_M + 16]
    if not len(seam) or not len(near_sea):
        raise RuntimeError('The original land or bed rim is missing')
    baseline = coast.make_bed_profile(bed_near, near_sea, height)
    prior_outline = polygonal(shapely.polygons(prior_faces[:, :, :2]))
    prior_edges = boundary_segments(prior_faces, prior_outline)
    prior_lines = shapely.linestrings(prior_edges[:, :, :2])
    prior_edges = prior_edges[shapely.length(shapely.intersection(prior_lines, prior_rim,
                                                               grid_size=PRECISION_M)) > TOLERANCE_M]
    if not len(prior_edges):
        raise RuntimeError('No source-backed edges along the prior replacement rim')
    prior_base = baseline(prior_edges[:, :, :2].reshape(-1, 2))[0].reshape(-1, 2)
    prior_delta = np.dstack((prior_edges[:, :, :2], prior_edges[:, :, 2] - prior_base))

    def blended_base(xy):
        base = np.concatenate([baseline(chunk)[0] for chunk in np.array_split(xy, 1 + len(xy) // 1900)])
        distance, _, offsets = project_land_profile(xy, prior_edges, prior_delta)
        fixed_distance = shapely.distance(shapely.points(xy), fixed_bed)
        approach_prior = coast.smoothstep(fixed_distance / np.maximum(distance + fixed_distance, 1e-6))
        return base, base + offsets * approach_prior * (1 - coast.smoothstep(distance / 14))

    original, bed_transition = blended_base(points)
    _, seam_base = blended_base(seam[:, :, :2].reshape(-1, 2))
    seam_base = seam_base.reshape(-1, 2)
    seam_delta = np.dstack((seam[:, :, :2], seam[:, :, 2] - seam_base))
    land_distance, land_z, adjustment = project_land_profile(points, seam, seam_delta)
    distance_bed = shapely.distance(points_geo, fixed_bed)
    distance_prior = shapely.distance(points_geo, prior_rim)
    distance_gap = shapely.distance(points_geo, gap)
    rim_distance = np.minimum(distance_bed, distance_prior)
    approach = coast.smoothstep(rim_distance / np.maximum(rim_distance + land_distance, 1e-6))
    influence = approach * (1 - coast.smoothstep(land_distance / 22))
    influence *= 1 - coast.smoothstep(distance_gap / BED_BLEND_RADIUS_M)
    z = bed_transition + adjustment * influence
    pin_land = shapely.distance(points_geo, land_join) <= 2 * PRECISION_M
    pin_bed = distance_bed <= 2 * PRECISION_M
    pin_prior = distance_prior <= 2 * PRECISION_M
    if np.any(pin_land & pin_bed):
        error = np.abs(land_z[pin_land & pin_bed] - original[pin_land & pin_bed]).max()
        if error > RIM_TOLERANCE_M:
            raise RuntimeError(f'Coincident land and retained-bed constraints differ by {error:.3f} m')
    z[pin_land] = land_z[pin_land]
    z[pin_bed] = original[pin_bed]
    if pin_prior.any():
        prior_levels = sample_triangles(prior_faces, points[pin_prior], tolerance=2 * PRECISION_M)
        shared_pin = (pin_land | pin_bed)[pin_prior]
        if (np.abs(z[pin_prior][shared_pin] - prior_levels[shared_pin]) > RIM_TOLERANCE_M).any():
            raise RuntimeError('The retained prior replacement meets the trial at conflicting heights')
        z[pin_prior] = prior_levels
    if not np.isfinite(z).all():
        raise RuntimeError('The trial cannot derive finite grades from the original terrain')
    # Follow the original supported land-facing contour at the interior branch
    # mouth. It remains explicitly open and gets no prefabricated cap geometry.
    hold = shapely.distance(points_geo, footprint.boundary) <= 2 * PRECISION_M
    locked = hold | pin_land | pin_bed | pin_prior
    if observe_constraints is not None:
        observe_constraints(points, faces, z, locked, pin_land)
    adjusted, relaxation = relax_interior_grades(points, z, faces, locked)
    adjusted, projected_iterations = resolve_steep_faces(points, faces, adjusted, z, locked)
    vertices = np.column_stack((points, np.round(adjusted, 6)))
    normals = face_normals(points, vertices[:, 2], faces)
    if (np.abs(normals[:, 2]) < 1e-10).any():
        raise RuntimeError('A replacement face has no projected area')
    grades = np.linalg.norm(normals[:, :2], axis=1) / np.abs(normals[:, 2])
    if grades.max() > MAX_GRADE:
        bad = grades.argmax()
        fixed = (hold | pin_land | pin_bed | pin_prior)[faces[bad]]
        delta = adjusted - z
        raise RuntimeError(f'{np.count_nonzero(grades > MAX_GRADE)} faces exceed the grade limit. '
                           f'Peak {grades[bad]:.4f} at {vertices[faces[bad]].tolist()}, '
                           f'fixed vertices {fixed.tolist()}, relaxation {delta[faces[bad]].tolist()} m. '
                           'No output written.')
    faces[normals[:, 2] < 0] = faces[normals[:, 2] < 0][:, [0, 2, 1]]
    land_audit = assert_profile(land_join, ground, vertices[faces], 'regraded land')
    mouth_xy = np.unique(shapely.get_coordinates(shapely.segmentize(mouth, 0.125)), axis=0)
    mouth_z = sample_triangles(vertices[faces], mouth_xy, tolerance=2 * PRECISION_M)
    if not np.isfinite(mouth_z).all():
        raise RuntimeError('Cannot sample the remaining open land branch mouth')
    return vertices, faces, {'land_join': land_audit, 'maximum_grade': float(grades.max()),
                             'branch_mouth_height_range_m': [float(mouth_z.min()), float(mouth_z.max())],
                             'grade_projection_iterations': projected_iterations,
                             'max_abs_bed_relaxation_m': float(np.max(np.abs(adjusted - z))),
                             **relaxation}


def main(*, coast_input=None, fine_input=None, output=None, observe_constraints=None):
    output = OUTPUT if output is None else output
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    topology = json.loads(TOPOLOGY_REPORT.read_text(encoding='utf-8'))
    verify_topology_inputs(topology)
    lower, upper = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    coast.LO, coast.HI = SCAN_LO, SCAN_HI
    _, height, _ = coast.supported_cells()
    raster = source_nodes()
    finite_support = source_support(np.isfinite(raster), lower, upper)
    shallow = source_support(np.isfinite(raster) & (raster <= coast.MAX_SOURCE_HEIGHT_M), lower, upper)
    ground, composed, land_audits = land_inputs(lower, upper,
        REGRADED_LAND / 'coast_5m_cutout.obj' if coast_input is None else coast_input,
        REGRADED_LAND / 'coast_1m_inset.obj' if fine_input is None else fine_input,
        SHARED / 'shore_1m.obj', SHARED / 'shore_gap_waterguided_trial.obj')
    land = polygonal(shapely.polygons(ground[:, :, :2]))
    base_v, base_f = coast.read_mesh(coast.BED)
    original_bed = base_v[base_f]
    source_bed = polygonal(shapely.polygons(original_bed[local_subset(original_bed, lower, upper, 12), :, :2]))
    source_occupied = shapely.union(land, source_bed, grid_size=PRECISION_M)
    scan = shapely.box(*lower, *upper)
    permitted, pockets, apron = approved_gap(finite_support, shallow, source_occupied, land, source_bed,
                                             scan, topology['land_apron_topology'])
    mouth = linear(shapely.difference(permitted.boundary, shapely.union(land.boundary,
                                   source_bed.boundary, grid_size=PRECISION_M), grid_size=PRECISION_M))
    if abs(mouth.length - apron['remaining_unattached_rim']['length_m']) > RIM_TOLERANCE_M:
        raise RuntimeError('The trial introduces an unclassified open end')
    bed_v, bed_f = coast.read_mesh(PRIOR / 'lanikai_retained_bed.obj')
    bed = bed_v[bed_f]
    local = local_subset(bed, lower, upper, 12)
    bed_shapes = shapely.polygons(bed[local, :, :2])
    bed_outline = polygonal(bed_shapes)
    existing_v, existing_f = coast.read_mesh(PRIOR / 'lanikai_route_replacement.obj')
    existing = existing_v[existing_f]
    local_existing = existing[local_subset(existing, lower, upper, 12)]
    existing_footprint = polygonal(shapely.polygons(local_existing[:, :, :2]))
    if existing_footprint.intersection(permitted).area > 1e-5:
        raise RuntimeError('The new fill overlaps a prior coast-gap replacement')
    allowed = shapely.union(shallow, pockets, grid_size=PRECISION_M)
    candidate_ids = np.flatnonzero(shapely.distance(bed_shapes, permitted) <= BED_BLEND_RADIUS_M)
    cut = np.zeros(len(bed_shapes), dtype=bool)
    for i in candidate_ids:
        outside = bed_shapes[i].difference(land).difference(allowed).area
        collides = bed_shapes[i].intersection(existing_footprint).area
        cut[i] = max(outside, collides) <= 1e-5
    retained = polygonal(bed_shapes[~cut])
    removed = polygonal(bed_shapes[cut])
    footprint = polygonal(shapely.difference(shapely.union(permitted, removed, grid_size=PRECISION_M),
                                             land, grid_size=PRECISION_M))
    retained_rim = contact(footprint.boundary, retained.boundary)
    old_open = contact(footprint.boundary, bed_outline.boundary)
    inherited_rim = linear(shapely.difference(old_open, permitted.boundary, grid_size=PRECISION_M))
    fixed_bed = linear(shapely.union(retained_rim, inherited_rim, grid_size=PRECISION_M))
    prior_rim = contact(footprint.boundary, existing_footprint.boundary)
    allowed_rim = shapely.union_all([land.boundary, fixed_bed, prior_rim, mouth], grid_size=PRECISION_M)
    untracked = footprint.boundary.difference(allowed_rim.buffer(TOLERANCE_M))
    if untracked.length > TOLERANCE_M:
        raise RuntimeError(f'The replacement creates {untracked.length:.3f} m of untracked free edge '
                           f'within {untracked.bounds}; longest parts: '
                           f'{[(line.length, line.bounds) for line in sorted(shapely.get_parts(untracked), key=lambda p: -p.length)[:4]]}')
    # The footprint gate admits only shallow cells and the audited apron.
    # The finite grid includes both so the land apron shares the same lattice.
    finite = np.isfinite(raster)
    usable = finite[:-1, :-1] & finite[:-1, 1:] & finite[1:, :-1] & finite[1:, 1:]
    row, col = np.where(usable)
    cells = footprint_cells(lower + np.column_stack((col, row)), footprint)
    tiles = shapely.intersection(cells[shapely.intersects(cells, footprint)], footprint, grid_size=PRECISION_M)
    points, faces = mesh_arrays(tiles)
    vertices, faces, solve_audit = solve_strip(points, faces, footprint, permitted, ground, land,
                                               bed[local], bed_outline, fixed_bed, prior_rim,
                                               local_existing, mouth, height,
                                               observe_constraints=observe_constraints)
    triangles = vertices[faces]
    mesh_shapes = shapely.polygons(triangles[:, :, :2])
    replacement = polygonal(mesh_shapes)
    areas = {'land_overlap_m2': replacement.intersection(land).area,
             'retained_bed_overlap_m2': replacement.intersection(retained).area,
             'prior_coast_gap_overlap_m2': replacement.intersection(existing_footprint).area,
             'footprint_error_m2': replacement.symmetric_difference(footprint).area,
             'internal_overlap_m2': abs(shapely.area(mesh_shapes).sum() - replacement.area),
             'area_beyond_approved_source_m2': replacement.difference(allowed).area}
    if max(areas.values()) > 1e-5:
        raise RuntimeError(f'Replacement violates geometry or source bounds: {areas}')
    occupied = shapely.union_all([land, bed_outline, existing_footprint], grid_size=PRECISION_M)
    updated = shapely.union_all([land, retained, existing_footprint, replacement], grid_size=PRECISION_M)
    coverage = audit_replacement_coverage(allowed, occupied, updated, permitted)
    bed_audit = audit_retained_seam(retained_rim, bed[local][~cut], triangles)
    inherited_audit = assert_profile(inherited_rim, bed[local], triangles, 'inherited seabed')
    prior_audit = assert_profile(prior_rim, local_existing, triangles, 'prior replacement')
    report = {'topology_audit_sha256': digest(TOPOLOGY_REPORT), 'input_sources': topology['sources'],
              'land_blends': land_audits, 'approximate_vertical_reference': 'Unaligned NAVD88 and CUDEM MSL',
              'source_height_ceiling_m': coast.MAX_SOURCE_HEIGHT_M, 'added_land_apron_m2': pockets.area,
              'remaining_unattached_branch_mouth_m': mouth.length, 'replacement_faces': len(faces),
              'inherited_open_bed_seam': inherited_audit, 'prior_replacement_seam': prior_audit,
              **areas, **coverage, **bed_audit, **solve_audit,
              'limitations': ('One continuous trial along the E760 component. The inland branch remains open. '
                              'Offline simulation checks do not establish Unreal visibility or traversal.')}
    keep = np.ones(len(bed_f), dtype=bool)
    keep[np.flatnonzero(local)[cut]] = False
    output.mkdir()
    save_mesh(output / 'continuous_bed.obj', vertices, faces)
    save_mesh(output / 'retained_bed.obj', bed_v, bed_f[keep])
    for label, (xyz, layout) in composed.items():
        with (output / V46_SURFACES[label].split('/')[-1]).open('x', encoding='ascii', newline='\n') as obj:
            obj.write('# Local easting, northing and height in meters. Composed provisional land regrade.\n')
            np.savetxt(obj, xyz, fmt='v %.6f %.6f %.6f')
            np.savetxt(obj, layout + 1, fmt='f %d %d %d')
    with (output / 'audit.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
