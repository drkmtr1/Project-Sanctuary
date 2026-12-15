"""Resolve conflicting pinned grade intervals in the continuous E760 trial.

All lattice cells are examined using the real land and bed attachment
heights. Repairable conflicts must belong to the bounded land meshes and
have exact vertex constraints. The trial keeps the preceding variants.
"""

import argparse
import json

import numpy as np
import shapely

import build_open_shore_continuous_trial as continuous
from audit_open_shore_support import SCAN_HI, SCAN_LO
from audit_open_shore_topology import shoreline_meshes
from build_open_shore_connector_trial import OUTPUT as CONNECTOR, changed_joins
from build_open_shore_land_regrade_trial import OUTPUT as LAND, MAX_EDIT_M, TARGETS, mesh_edges
from build_lanikai_route_bed_replacement import MAX_GRADE, PRECISION_M, TOLERANCE_M, V46_SURFACES, coast


OUTPUT = coast.DERIVED / 'noaa_e760_open_shore_coupled_land_trial'
CONTINUOUS_OUTPUT = continuous.OUTPUT.with_name(continuous.OUTPUT.name + '_coupled')
MAX_EXTRA_EDIT_M = 0.15
SLOPE_MARGIN = 0.0003


class CapturedConstraints(Exception):
    """Stop after preparing real pins, before generating meshes."""


def operators(corners):
    return np.linalg.inv(corners[:, 1:] - corners[:, :1]) @ np.array([[-1, 1, 0], [-1, 0, 1]])


def incompatible_intervals(points, faces, heights, locked):
    """Find one-free-vertex neighborhoods with disjoint 2D face constraints."""
    indexed = np.flatnonzero((~locked[faces]).sum(axis=1) == 1)
    references = faces[indexed]
    slots = np.argmax(~locked[references], axis=1)
    ids = references[np.arange(len(references)), slots]
    ops = operators(points[references])
    z = heights[references].copy()
    z[np.arange(len(z)), slots] = 0
    constant = np.einsum('fij,fj->fi', ops, z)
    direction = ops[np.arange(len(ops)), :, slots]
    squared = np.square(direction).sum(axis=1)
    linear = (direction * constant).sum(axis=1)
    radius_sq = np.square(linear) - squared * (np.square(constant).sum(axis=1) - MAX_GRADE**2)
    if (radius_sq < -1e-9).any():
        raise RuntimeError('One triangle has irreconcilable fixed constraints without a neighboring face')
    offset = np.sqrt(np.maximum(0, radius_sq))
    lower = (-linear - offset) / squared
    upper = (-linear + offset) / squared
    min_height = np.full(len(points), -np.inf)
    max_height = np.full(len(points), np.inf)
    np.maximum.at(min_height, ids, lower)
    np.minimum.at(max_height, ids, upper)
    incompatible = np.flatnonzero(min_height - max_height > TOLERANCE_M)
    conflicts = [{'free_vertex_east_north_m': points[i].tolist(), 'required_minimum_z_m': min_height[i],
                  'required_maximum_z_m': max_height[i]} for i in incompatible]
    return indexed[np.isin(ids, incompatible)], conflicts


def project_faces(initial, lower, upper, faces, op, limits, free):
    result = initial.copy()
    jacobian = np.where(free[faces][:, None, :], op, 0)
    for iteration in range(6000):
        gradients = np.einsum('fij,fj->fi', op, result[faces])
        norms = np.linalg.norm(gradients, axis=1)
        excess = norms - limits
        if excess.max() <= SLOPE_MARGIN / 2:
            return result, iteration
        bad = excess > 0
        derivatives = np.einsum('fij,fi->fj', jacobian[bad], gradients[bad] / norms[bad, None])
        scale = np.square(derivatives).sum(axis=1)
        if np.any((scale < 1e-14) & (excess[bad] > SLOPE_MARGIN / 2)):
            raise RuntimeError('A fixed land or bed face blocks the coupled solve')
        steps = -derivatives * (excess[bad] / np.maximum(scale, 1e-14))[:, None]
        at = faces[bad].ravel()
        total = np.bincount(at, weights=steps.ravel(), minlength=len(result))
        weight = np.bincount(at, weights=(derivatives != 0).ravel(), minlength=len(result))
        result[free] = np.clip(result[free] + total[free] / np.maximum(weight[free], 1), lower[free], upper[free])
    raise RuntimeError(f'Coupled grades did not converge. Peak excess {excess.max():.5f}')


def capture_inputs(coarse, fine):
    collected = {}

    def observe(points, faces, heights, locked, land_pin):
        collected.update(points=points, faces=faces, heights=heights, locked=locked, land_pin=land_pin)
        raise CapturedConstraints()

    try:
        continuous.main(coast_input=coarse, fine_input=fine, output=CONTINUOUS_OUTPUT,
                        observe_constraints=observe)
    except CapturedConstraints:
        return collected
    raise RuntimeError('The continuous solver did not provide attachment constraints')


def solve_land(coast_path, fine_path):
    data = capture_inputs(coast_path, fine_path)
    xy, faces, heights, locked, land_pin = (data[key] for key in ('points', 'faces', 'heights', 'locked', 'land_pin'))
    problem, conflicts = incompatible_intervals(xy, faces, heights, locked)
    if not len(problem):
        raise RuntimeError('No disjoint fixed-grade intervals remain in the tested inputs')
    active_bed = faces[problem]
    point_ids = np.unique(active_bed)
    index = {int(i): k for k, i in enumerate(point_ids)}
    bed_start = heights[point_ids]
    start = bed_start.tolist()
    free = (~locked[point_ids]).tolist()
    lo = (bed_start - 0.8).tolist()
    hi = (bed_start + 0.8).tolist()
    bed_constraints = np.vectorize(index.__getitem__)(active_bed)
    face_groups = [bed_constraints]
    op_groups = [operators(xy[active_bed])]
    limit_groups = [np.full(len(active_bed), MAX_GRADE - SLOPE_MARGIN)]
    meshes = {}
    converted = set()
    lower_scan, upper_scan = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    ground, _, _ = shoreline_meshes(lower_scan, upper_scan)
    boundary = shapely.union_all(shapely.polygons(xy[faces]), grid_size=PRECISION_M).boundary
    for label, source in zip(TARGETS, (coast_path, fine_path)):
        xyz, land_faces = coast.read_mesh(source)
        original, original_layout = coast.read_mesh(coast.DERIVED / V46_SURFACES[label])
        if not np.array_equal(land_faces, original_layout) or not np.array_equal(xyz[:, :2], original[:, :2]):
            raise RuntimeError(f'Invalid source layout for {label}')
        used = np.unique(land_faces)
        lookup = {tuple(xyz[i, :2]): int(i) for i in used}
        variables = {}
        for p in point_ids[land_pin[point_ids]]:
            source_point = lookup.get(tuple(xy[p]))
            if source_point is None or abs(xyz[source_point, 2] - heights[p]) > TOLERANCE_M:
                continue
            if p in converted:
                raise RuntimeError('A movable pin lies on more than one land actor')
            chosen = index[p]
            free[chosen] = True
            lo[chosen] = max(xyz[source_point, 2] - MAX_EXTRA_EDIT_M, original[source_point, 2] - MAX_EDIT_M)
            hi[chosen] = min(xyz[source_point, 2] + MAX_EXTRA_EDIT_M, original[source_point, 2] + MAX_EDIT_M)
            variables[source_point] = chosen
            converted.add(p)
        if not variables:
            meshes[label] = (xyz, land_faces, source)
            continue
        moved = np.array(list(variables))
        edges, counts = mesh_edges(land_faces)
        touched_edges = edges[(counts == 1) & np.isin(edges, moved).any(axis=1)]
        if any(line.difference(boundary.buffer(TOLERANCE_M)).length > TOLERANCE_M
               for line in shapely.linestrings(xyz[touched_edges, :2])):
            raise RuntimeError('A conflicting pin also controls an unrelated land boundary')
        touched = land_faces[np.isin(land_faces, moved).any(axis=1)]
        map_to_joint = dict(variables)
        for key in np.unique(touched):
            if key not in map_to_joint:
                map_to_joint[key] = len(start)
                height = float(xyz[key, 2])
                start.append(height)
                free.append(False)
                lo.append(height)
                hi.append(height)
        land_op = operators(xyz[touched, :2])
        old_grade = np.linalg.norm(np.einsum('fij,fj->fi', land_op, xyz[touched, 2]), axis=1)
        safe_limit = np.where(old_grade > MAX_GRADE, old_grade, MAX_GRADE - SLOPE_MARGIN)
        face_groups.append(np.vectorize(map_to_joint.__getitem__)(touched))
        op_groups.append(land_op)
        limit_groups.append(safe_limit)
        meshes[label] = (xyz, land_faces, source, variables, touched)
    if not converted:
        raise RuntimeError('No conflicting anchor can move within the allowed land meshes')
    z, iterations = project_faces(np.asarray(start), np.asarray(lo), np.asarray(hi), np.vstack(face_groups),
                                   np.vstack(op_groups), np.concatenate(limit_groups), np.asarray(free))
    z = np.round(z, 6)
    report = {'inspected_fill_faces': len(faces), 'fixed_bed_or_land_points': int(locked.sum()),
              'one_vertex_interval_conflicts': conflicts, 'affected_fill_faces': len(active_bed),
              'projection_iterations': iterations, 'land_actors': []}
    for label, record in list(meshes.items()):
        if len(record) == 3:
            continue
        xyz, land_faces, source, variables, touched = record
        revised = xyz.copy()
        for key, joint_key in variables.items():
            revised[key, 2] = z[joint_key]
        before, after = xyz[touched], revised[touched]
        affected = shapely.union_all(shapely.polygons(before[:, :, :2]), grid_size=PRECISION_M)
        joins = changed_joins(affected, before, after, ground, label)
        changes = revised[:, 2] - xyz[:, 2]
        report['land_actors'].append({'actor': label, 'input': source.relative_to(coast.ROOT).as_posix(),
                                      'changed_vertices': int(np.count_nonzero(changes)),
                                      'max_additional_shift_m': float(np.abs(changes).max()),
                                      'protected_contacts': joins})
        meshes[label] = (revised, land_faces, source)
    return meshes, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-bed', action='store_true',
                        help='Use the completed coupled land output to build the continuous bed trial.')
    args = parser.parse_args()
    if args.build_bed:
        audit = OUTPUT / 'audit.json'
        if not audit.is_file():
            raise RuntimeError('Run this generator without --build-bed first to create the audited land inputs')
        continuous.main(coast_input=OUTPUT / 'coast_5m_cutout.obj', fine_input=OUTPUT / 'coast_1m_inset.obj',
                        output=CONTINUOUS_OUTPUT)
        return
    if OUTPUT.exists() or CONTINUOUS_OUTPUT.exists():
        raise FileExistsError('Refusing to overwrite a coupled shoreline trial')
    meshes, report = solve_land(CONNECTOR / 'coast_5m_cutout.obj', LAND / 'coast_1m_inset.obj')
    OUTPUT.mkdir()
    for xyz, faces, source in meshes.values():
        with (OUTPUT / source.name).open('x', encoding='ascii', newline='\n') as obj:
            obj.write('# Local easting, northing and height in meters. Coupled provisional land regrade.\n')
            np.savetxt(obj, xyz, fmt='v %.6f %.6f %.6f')
            np.savetxt(obj, faces + 1, fmt='f %d %d %d')
    with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
