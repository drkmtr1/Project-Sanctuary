"""Fit the measured west tile-edge opening and two bounded CUDEM joins."""

import argparse
import json

import numpy as np
import shapely

import build_e1045_inland_coverage_trial as east


SEARCH = (-1100., -1170., -40., 720.)
SEED = (-100., -1122.)
OUTPUT = east.coast.DERIVED / 'noaa_west_inland_coverage_trial'
ACCEPTED = east.OUTPUT.with_name(east.OUTPUT.name + '_paired_closure')
BED = east.BED_ACTOR
RESTORED = 'E1045 inland restoration'
WATER_Z = .825
XY_TOL = 2 * east.PRECISION_M
NORTH_PIN = np.array([-953.9, 587.724])
SOUTH_BOX = (-65.708, -1132.276, -55.708, -1112.276)


def footprint(mesh):
    return shapely.union_all(shapely.polygons(mesh[:, :, :2]), grid_size=east.PRECISION_M)


def import_accepted():
    audit = json.loads((ACCEPTED / 'audit.json').read_text(encoding='utf-8'))
    if audit.get('status') != 'passed numerical guards' or audit.get('geometry_generated') is not True:
        raise RuntimeError('The accepted E1045 paired closure is required')
    terrain, _, records = east.read_existing(SEARCH, east.COMBINED_LIPS)
    patches = {BED: 'retained_bed.obj', RESTORED: 'restored_inland_terrain.obj'}
    low, high = np.reshape(SEARCH, (2, 2))
    for name, relative in patches.items():
        path = ACCEPTED / relative
        xyz, faces = east.coast.read_mesh(path)
        mesh = xyz[faces]
        xy = mesh[:, :, :2]
        select = ((xy.min(axis=1) <= high + 1) & (xy.max(axis=1) >= low - 1)).all(axis=1)
        terrain[name] = mesh[select]
        records = [row for row in records if row['actor'] != name]
        records.append({'actor': name, 'local_faces': int(select.sum()), **east.source_record(path)})
        if name == BED:
            full_bed, local_bed = mesh, select
    return terrain, full_bed, local_bed, records


def south_patch(bed, terrain):
    west, south, right, north = SOUTH_BOX
    bounds = shapely.box(*SOUTH_BOX)
    keep = shapely.covered_by(shapely.polygons(bed[:, :, :2]), bounds)
    original = bed[keep]
    if len(original) != 6 or footprint(original).symmetric_difference(bounds).area > XY_TOL:
        raise RuntimeError('Unexpected E1045 south bed topology')
    run = np.array([south, -1125.61, -1122.276, -1118.11, north])
    xy = np.column_stack((np.repeat([west, right], len(run)), np.tile(run, 2)))
    z = east.candidate_triangle_heights(original, xy)[:, 1]
    for idx, name in [(1, 'NOAA background 10m - provisional missing cells'), (3, 'SM_Beach_5m_Cutout')]:
        levels = east.candidate_triangle_heights(terrain[name], xy[idx:idx + 1])[0]
        if not np.isfinite(levels).all() or np.ptp(levels) > east.JOIN_ERROR_M:
            raise RuntimeError(f'Cannot identify the southwest bed pin against {name}')
        z[idx] = levels.mean()
    z[2] = np.interp(run[2], run[[1, 3]], z[[1, 3]])
    faces = [(i, i + 5, i + 1) for i in range(4)] + [(i + 1, i + 5, i + 6) for i in range(4)]
    result = np.column_stack((xy, z))[faces, :]
    east_edge = shapely.LineString([(right, south), (right, north)])
    return keep, result, east_edge


def north_patch(bed, terrain):
    shapes = shapely.polygons(bed[:, :, :2])
    at_pin = shapely.dwithin(shapes, shapely.Point(NORTH_PIN), XY_TOL)
    if at_pin.sum() != 1:
        raise RuntimeError('Unexpected north bed edge topology')
    coordinates = np.array([[-955.708, 587.724], [-945.708, 597.724]])
    shifts = np.array([.471, -.061])
    move = np.abs(bed[:, :, :2, None] - coordinates.T) <= XY_TOL
    replace = move.all(axis=2).any(axis=(1, 2))
    if replace.sum() != 6 or not np.all(replace[at_pin]):
        raise RuntimeError('Unexpected north bed patch fan')
    left, middle, right = bed[at_pin][0]
    if tuple(middle[:2]) != tuple(coordinates[0]) or abs(right[1] - NORTH_PIN[1]) > XY_TOL:
        raise RuntimeError('The north pin no longer lies on the expected triangle edge')
    z = east.candidate_triangle_heights(terrain['SM_Beach_5m_Cutout'], NORTH_PIN[None])[0]
    if not np.isfinite(z).all() or np.ptp(z) > east.JOIN_ERROR_M:
        raise RuntimeError('Cannot identify the northwest land pin')
    pin = (*NORTH_PIN, z.mean())
    result = np.concatenate((bed[replace & ~at_pin], [[left, middle, pin], [left, pin, right]]))
    match = (np.abs(result[:, :, :2, None] - coordinates.T) <= XY_TOL).all(axis=2)
    result[:, :, 2] += match @ shifts
    return replace, result, shapely.LineString()


def submerged_fringe_patch(bed, opening, support, grid, complete, local):
    """Fit measured wet terrain where it nearly meets the lower CUDEM rim."""
    polygons = shapely.polygons(bed[:, :, :2])
    lower_coast = shapely.box(-1100, 600, -940, 720)
    seam = opening.boundary.intersection(footprint(bed).boundary).intersection(lower_coast)
    nodes = np.unique(shapely.get_coordinates(shapely.segmentize(seam, .125)), axis=0)
    old = east.candidate_triangle_heights(bed, nodes)[:, 1]
    source = measured_height(grid, complete, local, nodes)
    distance = shapely.distance(shapely.points(nodes), support.boundary)
    # A 0.8 m fade forced a 76% slope between fixed rim samples. Allow
    # the taper to reach 3.4 m so the same wet lift changes gradually.
    fade = np.clip((3.4 - distance) / 3., 0, 1)
    # The original NOAA edge is wet in these reaches. Keep the adjusted
    # seabed submerged even at the conservative provisional trough height.
    desired = old + np.maximum(np.minimum(source, .62) - old, 0) * fade
    lift = desired - old
    changed = lift > east.PRECISION_M
    if not changed.any():
        raise RuntimeError('No measured submerged fringe contacts qualify')
    # Carry any raised original boundary vertex into all of its incident
    # faces, and split original triangles only at sampled rim vertices.
    tree = shapely.STRtree(polygons)
    node_idx, face_idx = tree.query(shapely.points(nodes[changed]), predicate='dwithin', distance=XY_TOL)
    raised_nodes, raised_levels = nodes[changed], desired[changed]
    replace = np.zeros(len(bed), dtype=bool)
    replace[face_idx] = True
    _, vertex_ids = np.unique(bed.reshape(-1, 3), axis=0, return_inverse=True)
    vertex_ids = vertex_ids.reshape(-1, 3)
    for _ in range(2):
        replace |= np.isin(vertex_ids, np.unique(vertex_ids[replace])).any(axis=1)
    result = []
    for face_id in np.flatnonzero(replace):
        indices = node_idx[face_idx == face_id]
        points = raised_nodes[indices]
        poly = shapely.snap(polygons[face_id], shapely.MultiPoint(points), XY_TOL)
        for triangle in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
            xy = shapely.get_coordinates(triangle)[:3]
            z = east.candidate_triangle_heights(bed[face_id:face_id + 1], xy)[:, 1]
            result.append(np.column_stack((xy, z)))
    xyz, faces = east.mesh_from_triangles(np.array(result))
    expected = xyz[:, 2].copy()
    points = shapely.points(xyz[:, :2])
    other = footprint(bed[~replace])
    fixed = shapely.distance(points, other.boundary) <= XY_TOL
    candidates, pins = shapely.STRtree(points).query(shapely.points(raised_nodes), predicate='dwithin', distance=XY_TOL)
    if len(candidates) != len(raised_nodes) or len(np.unique(pins)) != len(raised_nodes):
        raise RuntimeError('The submerged bed triangulation lost sampled seam vertices')
    if fixed[pins].any():
        raise RuntimeError('The submerged correction would move a fixed editor bed join')
    expected[pins] = raised_levels[candidates]
    fixed[pins] = True
    low, high = xyz[:, 2], np.maximum(xyz[:, 2], .62)
    limits = np.full(len(faces), east.MAX_GRADE - .0002)
    edges = np.unique(np.sort(np.vstack((faces[:, :2], faces[:, 1:], faces[:, ::2])), axis=1), axis=0)
    edge = edges[fixed[edges].all(axis=1)]
    grade = np.abs(np.diff(expected[edge], axis=1).ravel()) / np.linalg.norm(xyz[edge[:, 1], :2] - xyz[edge[:, 0], :2], axis=1)
    if grade.max(initial=0) > east.MAX_GRADE:
        worst = edge[grade.argmax()]
        raise RuntimeError(f'Fixed submerged bed edge requires {grade.max():.4f} grade at {np.column_stack((xyz[worst, :2], expected[worst])).tolist()}')
    answer, audit = east.solve_grade_closure(expected, np.where(fixed, expected, low),
                                             np.where(fixed, expected, high), faces, east.gradients(xyz[faces]), limits)
    if answer is None:
        residual = audit['checkpoints'][-1]
        raise RuntimeError(f'The bounded submerged bed grade solve failed: {residual}')
    xyz[:, 2] = np.round(answer, 6)
    return replace, xyz[faces], shapely.LineString()


def level_area(mesh, levels):
    """Measure the projected triangle area above a scalar level by clipping planes."""
    areas = shapely.area(shapely.polygons(mesh[:, :, :2]))
    above = levels > WATER_Z
    count = above.sum(axis=1)
    result = np.zeros(len(mesh))
    result[count == 3] = areas[count == 3]
    for raised in (True, False):
        selected = count == (1 if raised else 2)
        flags = above[selected] == raised
        z = np.take_along_axis(levels[selected], np.argsort(~flags, axis=1), axis=1)
        crossings = (z[:, :1] - WATER_Z) / (z[:, :1] - z[:, 1:])
        fraction = np.prod(crossings, axis=1)
        result[selected] = areas[selected] * (fraction if raised else 1 - fraction)
    return result


def certify_bed_patch(name, bed, replace, new, fixed_extra, terrain):
    old = bed[replace]
    old_fp, new_fp = footprint(old), footprint(new)
    if old_fp.symmetric_difference(new_fp).area > XY_TOL:
        raise RuntimeError(f'{name}: bed footprint changed')
    old_faces = shapely.polygons(bed[~replace, :, :2])
    neighbor_fp = shapely.union_all(old_faces[shapely.dwithin(old_faces, old_fp, XY_TOL)],
                                    grid_size=east.PRECISION_M)
    seam = old_fp.boundary.intersection(neighbor_fp.boundary).union(fixed_extra)
    samples = np.unique(shapely.get_coordinates(shapely.segmentize(seam, .25)), axis=0)
    before = east.candidate_triangle_heights(old, samples)
    after = east.candidate_triangle_heights(new, samples)
    error = float(np.abs(before - after).max())
    if not np.isfinite(error) or error > east.JOIN_ERROR_M:
        raise RuntimeError(f'{name}: the regrade moves an outer bed seam by {error:.6f} m')
    land = np.concatenate([m for label, m in terrain.items() if label != BED])
    land_xy = shapely.polygons(land[:, :, :2])
    overlap_triangles = land[shapely.intersects(land_xy, old_fp)]
    overlap = old_fp.intersection(footprint(overlap_triangles)).area
    old_protrusion, old_coplanar = east.land_overlap_audit(old, overlap_triangles)
    protrusion, coplanar = east.land_overlap_audit(new, overlap_triangles)
    grade = float(east.face_grades(new).max())
    if max(protrusion, 0.) > east.JOIN_ERROR_M or coplanar > east.PRECISION_M or grade > east.MAX_GRADE:
        raise RuntimeError(f'{name}: unacceptable bed overlap, protrusion or grade ({coplanar}, {protrusion}, {grade})')
    original_areas = float(level_area(old, old[:, :, 2]).sum())
    raised_areas = float(level_area(new, new[:, :, 2]).sum())
    displacement = new[:, :, 2] - east.candidate_triangle_heights(old, new[:, :, :2].reshape(-1, 2))[:, 1].reshape(-1, 3)
    if name in ('south', 'submerged_fringe') and raised_areas > east.PRECISION_M:
        raise RuntimeError(f'{name}: the bed taper would raise provisional wet terrain above water')
    return {'bounds_east_north_m': old_fp.bounds, 'faces_before_after': [len(old), len(new)],
            'unchanged_buried_overlap_m2': overlap, 'max_protrusion_before_after_m': [old_protrusion, protrusion],
            'near_coplanar_overlap_before_after_m2': [old_coplanar, coplanar], 'peak_grade': grade,
            'protected_bed_join_samples': len(samples), 'max_protected_bed_join_shift_m': error,
            'max_bed_lift_m': float(displacement.max()), 'max_bed_lower_m': float(-displacement.min()),
            'above_approximate_water_before_after_m2': [original_areas, raised_areas]}


def measured_height(grid, complete, local, xy):
    """Sample complete native cells, including points on their no-data boundary."""
    fractional = np.column_stack(((xy[:, 0] - local.c) / local.a, (xy[:, 1] - local.f) / local.e))
    base = np.floor(fractional).astype(int)
    answer = np.full(len(xy), np.nan)
    tolerance = XY_TOL / east.SOURCE_RESOLUTION
    for dx, dy in ((0, 0), (-1, 0), (0, -1), (-1, -1), (1, 0), (0, 1), (1, 1), (-1, 1), (1, -1)):
        c, r = (base + [dx, dy]).T
        uc, vr = (fractional - np.column_stack((c, r))).T
        usable = (np.isnan(answer) & (r >= 0) & (c >= 0) & (r < complete.shape[0]) & (c < complete.shape[1])
                  & (uc >= -tolerance) & (vr >= -tolerance) & (uc <= 1 + tolerance) & (vr <= 1 + tolerance))
        i = np.flatnonzero(usable)
        i = i[complete[r[i], c[i]]]
        c, r = c[i], r[i]
        u, v = np.clip(uc[i], 0, 1), np.clip(vr[i], 0, 1)
        nw, ne, sw, se = grid[r, c], grid[r, c + 1], grid[r + 1, c], grid[r + 1, c + 1]
        answer[i] = np.where(u + v <= 1, nw + (ne - nw) * u + (sw - nw) * v,
                             se + (sw - se) * (1 - u) + (ne - se) * (1 - v))
    if not np.isfinite(answer).all():
        i = np.flatnonzero(~np.isfinite(answer))
        raise RuntimeError(f'{len(i)} requested vertices exceed finite NOAA cells: {xy[i[:3]].tolist()}')
    return answer


def fit_terrain(target, terrain, support, grid, complete, local, report):
    seam_nodes = east.retained_breakpoints(terrain, target)
    xy_faces = east.supported_triangles(target, complete, local, seam_nodes)
    vertices, faces = east.mesh_from_triangles(np.dstack((xy_faces, np.zeros(xy_faces.shape[:2]))))
    xy = vertices[:, :2]
    vertices[:, 2] = measured_height(grid, complete, local, xy)
    reference = vertices.copy()
    rim = shapely.distance(shapely.points(xy), target.boundary) <= XY_TOL
    q = xy[rim]
    levels = np.array([east.candidate_triangle_heights(mesh, q) for mesh in terrain.values()])
    available = np.isfinite(levels[:, :, 0]).any(axis=0)
    local_levels = levels[:, available]
    low, high = np.nanmin(local_levels[:, :, 0], axis=0), np.nanmax(local_levels[:, :, 1], axis=0)
    if (high - low).max() > east.JOIN_ERROR_M:
        raise RuntimeError(f'{np.count_nonzero(high-low>east.JOIN_ERROR_M)} incompatible retained terrain pins after bed repair')
    if (shapely.distance(shapely.points(q[~available]), support.boundary) > XY_TOL).any():
        raise RuntimeError('An unattached rim vertex lies beyond the measured source edge')
    delta = np.zeros(len(vertices))
    delta[np.flatnonzero(rim)[available]] = (low + high) / 2 - reference[rim, 2][available]
    correction = east.harmonic_correction(reference, faces, rim, delta)
    vertices[:, 2] = np.round(reference[:, 2] + correction, 6)
    native_grades = east.face_grades(reference[faces])
    center = xy[faces].mean(axis=1)
    distance = shapely.distance(shapely.points(center), target.boundary)
    coastal = center[:, 1] >= 580
    preserve = (native_grades <= east.STEEP_GRADE) & ((distance > east.JOIN_BAND_M) | coastal)
    vertices, solver = east.protect_interior_grades(reference, faces, vertices, rim, native_grades, preserve, closure=True)
    fit = vertices[faces]
    grades = east.face_grades(fit)
    added = (grades > east.STEEP_GRADE) & (native_grades <= east.STEEP_GRADE)
    worst = np.flatnonzero(added)[np.argsort(grades[added])[-12:][::-1]]
    occupied = shapely.union_all([footprint(mesh) for mesh in terrain.values()], grid_size=east.PRECISION_M)
    xy_polygons = shapely.polygons(fit[:, :, :2])
    total_area = float(shapely.area(xy_polygons).sum())
    mesh_shape = footprint(fit)
    overlap = mesh_shape.intersection(occupied).area
    if overlap > 2e-5 or abs(mesh_shape.area - total_area) > 2e-5:
        raise RuntimeError(f'The fitted terrain overlaps existing or new faces ({overlap:.7f} m²)')
    joins = np.unique(np.vstack((seam_nodes, shapely.get_coordinates(shapely.segmentize(target.boundary, .25)))), axis=0)
    tied = np.array([east.candidate_triangle_heights(m, joins) for m in terrain.values()])
    measured = np.isfinite(tied[:, :, 0]).any(axis=0)
    tied = tied[:, measured]
    lo, hi = np.nanmin(tied[:, :, 0], axis=0), np.nanmax(tied[:, :, 1], axis=0)
    actual = east.candidate_triangle_heights(fit, joins[measured])
    error = float(np.abs(actual - np.column_stack((lo, hi))).max())
    if not np.isfinite(error) or error > east.JOIN_ERROR_M:
        raise RuntimeError(f'Measured terrain join fails: {error:.7f} m')
    source_edge_error = float(np.abs(vertices[rim, 2][~available] - reference[rim, 2][~available]).max(initial=0))
    if source_edge_error > east.PRECISION_M:
        raise RuntimeError('The fitted terrain changes a source edge without existing neighbors')
    above_ref = level_area(reference[faces], reference[faces, 2])
    above_fit = level_area(fit, fit[:, :, 2])
    changes = np.abs(vertices[:, 2] - reference[:, 2])
    report.update({'terrain_faces': len(faces), 'terrain_vertices': len(vertices), 'terrain_area_m2': total_area,
                   'max_join_error_m': error, 'retained_join_samples': int(measured.sum()),
                   'unattached_sampled_source_edge_vertices': int((~available).sum()),
                   'unattached_source_edge_max_shift_m': source_edge_error,
                   'installed_surface_xy_overlap_m2': overlap, 'peak_grade_native_fitted': [float(native_grades.max()), float(grades.max())],
                   'max_source_height_change_m': float(changes.max()), 'source_height_change_p90_m': float(np.percentile(changes, 90)),
                   'newly_over_45_face_count': int(added.sum()), 'newly_over_45_coastal_face_count': int((added & coastal).sum()),
                   'newly_over_45_beyond_join_face_count': int((added & (distance > east.JOIN_BAND_M)).sum()),
                   'newly_over_45_area_m2': float(shapely.area(xy_polygons[added]).sum()),
                   'steep_face_examples': [{'native_vertices_xyz': reference[faces[i]].tolist(),
                                            'fitted_vertices_xyz': fit[i].tolist(),
                                            'fixed_vertices': rim[faces[i]].tolist(),
                                            'distance_to_edge_m': float(distance[i]), 'coastal': bool(coastal[i]),
                                            'native_grade': float(native_grades[i]), 'fitted_grade': float(grades[i])}
                                           for i in worst],
                   'above_approximate_water_source_fitted_m2': [float(above_ref.sum()), float(above_fit.sum())],
                   'coastal_native_area_below_approximate_water_m2': float((shapely.area(xy_polygons[coastal]) - above_ref[coastal]).sum()),
                   'sum_absolute_per_face_dry_area_change_m2': float(np.abs(above_fit - above_ref).sum()),
                   'grade_solver': solver})
    if solver.get('status') == 'rejected' or (added & preserve).any():
        raise RuntimeError('The west fit introduces steep faces outside allowed inland join bands')
    return vertices, faces


def analyze(report, fringe=False):
    grid, complete, local, support, source = east.read_native_source(SEARCH)
    terrain, bed, original_rows, inputs = import_accepted()
    footprints = {name: footprint(mesh) for name, mesh in terrain.items()}
    occupied = shapely.union_all(list(footprints.values()), grid_size=east.PRECISION_M)
    opening, contact, geometry = east.opening_component(occupied, support, SEARCH, SEED)
    free_length = opening.length - contact.length
    measured_rim = support.boundary.buffer(XY_TOL)
    perimeter = opening.boundary.intersection(measured_rim).length
    raster_tolerance_area = XY_TOL * opening.length
    report.update({'source': source, 'candidate_actors': inputs, 'opening': geometry,
                   'unattached_perimeter_m': free_length, 'perimeter_within_source_edge_tolerance_m': perimeter,
                   'approximate_water_plane_m': WATER_Z,
                   'limitations': 'Provisional vertical datums, not a surveyed tide or terrain. Native no-data and exposed measured coastal edges remain open. Terrain fit is numerically assessed only.'})
    if geometry['read_window_contact_m'] > XY_TOL or geometry['area_outside_finite_source_m2'] > raster_tolerance_area:
        raise RuntimeError('The measured opening would be truncated or exceeds finite source support')
    if abs(free_length - perimeter) > .05:
        raise RuntimeError('Retained terrain and native source do not jointly bound the measured opening')
    local_bed = terrain[BED]
    south, south_faces, south_join = south_patch(local_bed, terrain)
    north, north_faces, north_join = north_patch(local_bed, terrain)
    report['bed_patches'] = {'south': certify_bed_patch('south', local_bed, south, south_faces, south_join, terrain),
                             'north': certify_bed_patch('north', local_bed, north, north_faces, north_join, terrain)}
    remove = south | north
    additions = np.concatenate((south_faces, north_faces))
    if fringe:
        submerged, submerged_faces, submerged_join = submerged_fringe_patch(local_bed, opening, support, grid, complete, local)
        if (submerged & remove).any():
            raise RuntimeError('The additional submerged fit overlaps the independent bed repairs')
        report['bed_patches']['submerged_fringe'] = certify_bed_patch('submerged_fringe', local_bed, submerged,
                                                                    submerged_faces, submerged_join, terrain)
        remove |= submerged
        additions = np.concatenate((additions, submerged_faces))
    terrain[BED] = np.concatenate((local_bed[~remove], additions))
    report['terrain_fit'] = {}
    land = fit_terrain(opening, terrain, support, grid, complete, local, report['terrain_fit'])
    removed = np.zeros(len(bed), dtype=bool)
    removed[np.flatnonzero(original_rows)[remove]] = True
    return land, east.mesh_from_triangles(np.concatenate((bed[~removed], additions)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write trial geometry only after all numerical guards pass')
    parser.add_argument('--fit-submerged-fringe', action='store_true', help='Test an additional measured wet CUDEM join fit')
    args = parser.parse_args()
    if args.write and OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    report = {'seed_east_north_m': SEED, 'search_east_north_m': SEARCH, 'geometry_generated': False}
    try:
        land, bed = analyze(report, fringe=args.fit_submerged_fringe)
    except (RuntimeError, ValueError) as failure:
        report.update({'status': 'rejected', 'reason': str(failure)})
        print(json.dumps(report, indent=2))
        raise SystemExit(1)
    report.update({'status': 'passed numerical guards', 'geometry_generated': args.write})
    if args.write:
        OUTPUT.mkdir()
        for name, (vertices, faces) in (('restored_west_terrain.obj', land), ('retained_bed.obj', bed)):
            with (OUTPUT / name).open('x', encoding='ascii', newline='\n') as stream:
                stream.write('# NOAA west opening trial. Local easting/northing/Z in meters.\n')
                np.savetxt(stream, vertices, fmt='v %.6f %.6f %.6f')
                np.savetxt(stream, faces + 1, fmt='f %d %d %d')
        with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
