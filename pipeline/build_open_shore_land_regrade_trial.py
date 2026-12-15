"""Regrade the original coastal land rim for a continuous E760 bed trial.

Both land sources keep their horizontal positions and triangles. Existing
unrelated mesh edges are held fixed and all vertical changes are bounded.
This artistic trial does not establish a surveyed shoreline or datum shift.
"""

import json

import numpy as np
import shapely

from audit_open_shore_support import SCAN_HI, SCAN_LO, component_at_probe, source_nodes
from audit_open_shore_topology import contact, shoreline_meshes, source_support
from build_lanikai_route_bed_replacement import MAX_GRADE, PRECISION_M, TOLERANCE_M, V46_SURFACES, coast


TARGETS = ('SM_Beach_5m_Cutout', 'SM_Coast_1m_Provisional')
OUTPUT = coast.DERIVED / 'noaa_e760_open_shore_land_regrade_trial'
RIM_GRADE = 0.47
MAX_EDIT_M = 0.60
APRON_RADIUS_M = 4.0
EDIT_RADII_M = (15.0, 8.0)
NUMERIC_MARGIN = 0.0002


def mesh_edges(faces):
    return np.unique(np.sort(np.vstack((faces[:, :2], faces[:, 1:], faces[:, ::2])), axis=1),
                     axis=0, return_counts=True)


def profile_constraints(heights, locked, edges, edge_xy, faces, operators, face_grade):
    """Project locally violated edge and face bounds until all are jointly met."""
    result = heights.copy()
    ridge_limits = RIM_GRADE * np.linalg.norm(np.diff(edge_xy, axis=1)[:, 0], axis=1)
    face_matrix = np.where(locked[faces][:, None, :], 0, operators)
    edge_matrix = np.where(locked[edges], 0, np.array([-1.0, 1.0]))
    edge_norm = np.square(edge_matrix).sum(axis=1)
    edge_index = edges.ravel()
    face_index = faces.ravel()
    lower, upper = heights - MAX_EDIT_M, heights + MAX_EDIT_M
    count = len(heights)
    for iteration in range(12000):
        edge_delta = result[edges[:, 1]] - result[edges[:, 0]]
        edge_error = np.abs(edge_delta) - ridge_limits
        gradients = np.einsum('fij,fj->fi', operators, result[faces])
        magnitudes = np.linalg.norm(gradients, axis=1)
        face_error = magnitudes - face_grade
        if max(edge_error.max(), face_error.max()) <= NUMERIC_MARGIN:
            return result, iteration
        hit_e = edge_error > 0
        hit_f = face_error > 0
        dirs = gradients[hit_f] / magnitudes[hit_f, None]
        face_vectors = np.einsum('fij,fi->fj', face_matrix[hit_f], dirs)
        face_norms = np.square(face_vectors).sum(axis=1)
        if np.any((edge_norm == 0) & (edge_error > NUMERIC_MARGIN)) or np.any(
            (face_norms < 1e-14) & (face_error[hit_f] > NUMERIC_MARGIN)
        ):
            raise RuntimeError('A protected source boundary makes the rim grade constraints infeasible')
        edge_vectors = edge_matrix[hit_e] * np.sign(edge_delta[hit_e, None])
        edge_step = -edge_vectors * (edge_error[hit_e] / np.maximum(edge_norm[hit_e], 1e-14))[:, None]
        face_step = -face_vectors * (face_error[hit_f] / np.maximum(face_norms, 1e-14))[:, None]
        ids = np.concatenate((edge_index.reshape(-1, 2)[hit_e].ravel(),
                              face_index.reshape(-1, 3)[hit_f].ravel()))
        vectors = np.concatenate((edge_vectors.ravel(), face_vectors.ravel()))
        steps = np.concatenate((edge_step.ravel(), face_step.ravel()))
        aggregate = np.bincount(ids, weights=steps, minlength=count)
        share = np.bincount(ids, weights=(vectors != 0), minlength=count)
        movable = ~locked
        result[movable] = np.clip(result[movable] + aggregate[movable] / np.maximum(share[movable], 1),
                                  lower[movable], upper[movable])
    worst_edge = edges[edge_error.argmax()]
    worst_face = faces[face_error.argmax()]
    raise RuntimeError(f'Rim constraints have not converged. Remaining edge error {edge_error.max():.4f} m '
                       f'at {edge_xy[edge_error.argmax()].tolist()}, locked={locked[worst_edge].tolist()}. '
                       f'Face grade error {face_error.max():.4f}, locked={locked[worst_face].tolist()}. '
                       'No output generated.')


def analyze():
    lower, upper = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    raster = source_nodes()
    finite = np.isfinite(raster)
    shallow = source_support(finite & (raster <= coast.MAX_SOURCE_HEIGHT_M), lower, upper)
    full_support = source_support(finite, lower, upper)
    ground, land, seabed = shoreline_meshes(lower, upper)
    occupied = shapely.union(land, seabed, grid_size=PRECISION_M)
    shallow_gap = component_at_probe(shapely.difference(shallow, occupied, grid_size=PRECISION_M))
    finite_gap = component_at_probe(shapely.difference(full_support, occupied, grid_size=PRECISION_M))
    possible_shore = contact(finite_gap.boundary, land.boundary)
    shoreline = contact(possible_shore, shallow_gap.buffer(APRON_RADIUS_M))
    other = shapely.union_all(shapely.polygons(np.concatenate([
        triangles for label, triangles in ground.items() if label not in TARGETS
    ])[:, :, :2]), grid_size=PRECISION_M)
    meshes = []
    # Register exact shared points across both sources before assigning heights.
    keys = {}
    for label, radius in zip(TARGETS, EDIT_RADII_M):
        source = coast.DERIVED / V46_SURFACES[label]
        xyz, faces = coast.read_mesh(source)
        edges, counts = mesh_edges(faces)
        outer = edges[counts == 1]
        xy = xyz[:, :2]
        box_min = np.asarray(shoreline.bounds[:2]) - radius
        box_max = np.asarray(shoreline.bounds[2:]) + radius
        local = ((xy >= box_min) & (xy <= box_max)).all(axis=1)
        selected_edges = outer[local[outer].any(axis=1)]
        lines = shapely.linestrings(xy[selected_edges])
        attached_length = shapely.length(shapely.intersection(lines, shoreline, grid_size=PRECISION_M))
        attached = attached_length > TOLERANCE_M
        constrained_edges = selected_edges[attached]
        jumps = np.diff(xyz[constrained_edges], axis=1)[:, 0]
        steep = np.abs(jumps[:, 2]) > RIM_GRADE * np.linalg.norm(jumps[:, :2], axis=1)
        if not steep.any():
            raise RuntimeError(f'{label} has no steep points on the targeted source rim')
        near_sharp = shapely.distance(shapely.points(xy[local]), shapely.union_all(lines[attached][steep])) <= radius
        changeable = np.flatnonzero(local)[near_sharp]
        unrelated = selected_edges[attached_length < shapely.length(lines) - TOLERANCE_M]
        protected = set(unrelated.ravel())
        nearby_other = shapely.distance(shapely.points(xy[changeable]), other) <= TOLERANCE_M
        protected.update(changeable[nearby_other])
        touched_faces = faces[np.isin(faces, changeable).any(axis=1)]
        needed = np.unique(np.concatenate((touched_faces.ravel(), constrained_edges.ravel())))
        available = set(changeable)
        index = np.full(len(xyz), -1, dtype=int)
        for i in needed:
            existing = tuple(xyz[i])
            index[i] = keys.setdefault(existing, len(keys))
        meshes.append({'label': label, 'source': source, 'xyz': xyz, 'faces': faces,
                       'edges': constrained_edges, 'touched_faces': touched_faces,
                       'index': index, 'needed': needed, 'protected': protected, 'available': available})

    points = np.asarray(list(keys))
    locked = np.zeros(len(points), dtype=bool)
    edge_sets, face_sets, operators = [], [], []
    for mesh in meshes:
        index = mesh['index']
        locked_local = [i for i in mesh['needed'] if i in mesh['protected'] or i not in mesh['available']]
        locked[index[np.asarray(locked_local, dtype=int)]] = True
        edge_sets.append(index[mesh['edges']])
        face_sets.append(index[mesh['touched_faces']])
        corners = mesh['xyz'][mesh['touched_faces'], :2]
        matrix = np.linalg.inv(corners[:, 1:] - corners[:, :1]) @ np.array([[-1, 1, 0], [-1, 0, 1]])
        operators.append(matrix)
    edges = np.vstack(edge_sets)
    faces = np.vstack(face_sets)
    slope_matrices = np.vstack(operators)
    grade0 = np.linalg.norm(np.einsum('fij,fj->fi', slope_matrices, points[faces, 2]), axis=1)
    # Allow inherited steep land faces only at their existing grade. Keep new
    # grades a small numerical margin below the public 50% threshold.
    fully_locked = locked[faces].all(axis=1)
    grade_limit = np.where(fully_locked | (grade0 > MAX_GRADE), grade0, MAX_GRADE - 4 * NUMERIC_MARGIN)
    result, iterations = profile_constraints(points[:, 2], locked, edges, points[edges, :2],
                                              faces, slope_matrices, grade_limit)
    result = np.round(result, 6)
    changes = np.abs(result - points[:, 2])
    slope1 = np.linalg.norm(np.einsum('fij,fj->fi', slope_matrices, result[faces]), axis=1)
    run = np.linalg.norm(np.diff(points[edges, :2], axis=1)[:, 0], axis=1)
    rise = np.abs(result[edges[:, 1]] - result[edges[:, 0]])
    if changes.max() > MAX_EDIT_M + PRECISION_M or changes[locked].max(initial=0) > PRECISION_M:
        raise RuntimeError(f'Trial displacement {changes.max():.6f} m, with '
                           f'{changes[locked].max(initial=0):.6f} m on a locked edge')
    if rise.max() <= 0 or (rise / run).max() > RIM_GRADE + 2 * NUMERIC_MARGIN:
        raise RuntimeError('Final rim slope exceeds the target')
    if ((grade0 <= MAX_GRADE) & (slope1 > MAX_GRADE + 1e-8)).any() or (
        slope1 - grade0 > 2 * NUMERIC_MARGIN
    )[grade0 > MAX_GRADE].any():
        raise RuntimeError('The trial introduces or worsens a steep land face')
    details = []
    for mesh in meshes:
        revised = mesh['xyz'].copy()
        ids = mesh['needed']
        revised[ids, 2] = result[mesh['index'][ids]]
        mesh['revised'] = revised
        delta = revised[:, 2] - mesh['xyz'][:, 2]
        details.append({'mesh_actor': mesh['label'],
                        'source_mesh': mesh['source'].relative_to(coast.ROOT).as_posix(),
                        'regraded_vertices': int(np.count_nonzero(np.abs(delta) > PRECISION_M)),
                        'maximum_abs_delta_m': float(np.abs(delta).max()),
                        'changed_land_faces': int((delta[mesh['faces']] != 0).any(axis=1).sum())})
    return meshes, {
        'coverage_bounds_east_north_m': [*lower, *upper],
        'selected_land_rim_m': shoreline.length,
        'source_component_area_m2': shallow_gap.area,
        'land_apron_radius_m': APRON_RADIUS_M,
        'max_rim_grade_before': float((np.abs(np.diff(points[edges, 2], axis=1)[:, 0]) / run).max()),
        'max_rim_grade_after': float(np.max(rise / run)),
        'height_change_cap_m': MAX_EDIT_M,
        'maximum_abs_height_change_m': float(changes.max()),
        'max_protected_vertex_displacement_m': float(changes[locked].max(initial=0)),
        'new_faces_above_50_percent_grade': 0,
        'audit_allowance_for_preexisting_grade_difference': 2 * NUMERIC_MARGIN,
        'iterations': iterations,
        'meshes': details,
        'limitations': ('Artistic shoreline regrade. Footprints and triangle topology stay fixed. '
                        'This trial only modifies the specified land meshes and does not fill the '
                        'associated bed or inland branch. Safe graded renderable and colliding bed '
                        'connections and actual Unreal verification are still required.'),
    }


def main():
    if OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    meshes, report = analyze()
    OUTPUT.mkdir()
    for mesh in meshes:
        with (OUTPUT / mesh['source'].name).open('x', encoding='ascii', newline='\n') as obj:
            obj.write('# Local easting, northing and height in meters. Provisional shoreline regrade.\n')
            np.savetxt(obj, mesh['revised'], fmt='v %.6f %.6f %.6f')
            np.savetxt(obj, mesh['faces'] + 1, fmt='f %d %d %d')
    with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
