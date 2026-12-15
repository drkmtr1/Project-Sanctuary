"""Adjust the single coarse land edge implicated in the E789 connector wedge.

This applies after the paired coastal regrade. It holds the connector and the
fine-land mesh fixed and searches for the smallest millimeter-scale change
that lets the three verified fixed-edge paths admit a continuous profile.
This is an artistic geometric trial between differently referenced datasets.
"""

import hashlib
import json

import numpy as np
import shapely

from audit_open_shore_support import SCAN_HI, SCAN_LO, component_at_probe, source_nodes
from audit_open_shore_topology import contact, shoreline_meshes, source_support
from build_lanikai_route_bed_replacement import (
    MAX_GRADE, PRECISION_M, TOLERANCE_M, V46_SURFACES, coast, face_normals, sample_triangles,
)
from build_open_shore_land_regrade_trial import OUTPUT as REGRADED, TARGETS, mesh_edges


OUTPUT = coast.DERIVED / 'noaa_e760_open_shore_connector_trial'
WEDGE_TIP = np.array([786.1, -178.11])
MOVING_POINT = np.array([791.1, -178.11])
HIGH = np.array([[787.1, -178.11], [788.1, -178.11], [789.1, -178.11]])
LOW = np.array([[787.1, -176.443333], [788.1, -174.776667], [789.1, -173.11]])
MAX_LOWERING_M = 0.1
WEDGE_TARGET = 0.498


def grade(xyz, faces):
    normals = face_normals(xyz[:, :2], xyz[:, 2], faces)
    return np.linalg.norm(normals[:, :2], axis=1) / np.abs(normals[:, 2])


def triangle_profile(tip_xy, low_xyz, high_xyz, tip_z):
    xy = np.vstack((tip_xy, low_xyz[-1, :2], high_xyz[-1, :2]))
    z = np.array([tip_z, low_xyz[-1, 2], high_xyz[-1, 2]])
    gradient = np.linalg.solve(xy[1:] - xy[:1], z[1:] - z[0])
    probes = np.vstack((low_xyz, high_xyz))
    expected = z[0] + (probes[:, :2] - tip_xy) @ gradient
    return float(np.linalg.norm(gradient)), float(np.max(np.abs(expected - probes[:, 2])))


def changed_joins(footprint, before, after, ground, owner):
    result = []
    for name, xyz in ground.items():
        if name == owner:
            continue
        shape = shapely.polygons(xyz[:, :, :2])
        close = shapely.intersects(shape, footprint.buffer(TOLERANCE_M))
        if not close.any():
            continue
        geometry = shapely.union_all(shape[close], grid_size=PRECISION_M)
        overlap = footprint.intersection(geometry).area
        if overlap > 1e-5:
            raise RuntimeError(f'The adjusted coarse faces overlap {name} in XY')
        interface = shapely.intersection(footprint, geometry.boundary, grid_size=PRECISION_M)
        xy = np.unique(shapely.get_coordinates(shapely.segmentize(interface, 0.125)), axis=0)
        if not len(xy):
            continue
        old = sample_triangles(before, xy, tolerance=2 * PRECISION_M)
        new = sample_triangles(after, xy, tolerance=2 * PRECISION_M)
        if not np.isfinite(np.column_stack((old, new))).all():
            raise RuntimeError(f'Missing sampled join toward {name}')
        error = float(np.abs(old - new).max())
        if error > TOLERANCE_M:
            raise RuntimeError(f'The adjusted coarse faces move the existing {name} join by {error:.4f} m')
        result.append({'neighbor': name, 'length_m': interface.length, 'samples': len(xy),
                       'max_join_shift_m': error})
    return result


def analyze():
    owner = TARGETS[0]
    original_path = coast.DERIVED / V46_SURFACES[owner]
    reg_path = REGRADED / original_path.name
    original, layout = coast.read_mesh(original_path)
    xyz, faces = coast.read_mesh(reg_path)
    if not np.array_equal(layout, faces) or not np.array_equal(original[:, :2], xyz[:, :2]):
        raise RuntimeError('The prior coastal regrade no longer matches the original source topology')
    indices = np.flatnonzero(np.all(xyz[:, :2] == MOVING_POINT, axis=1))
    if len(indices) != 1:
        raise RuntimeError('Expected one surveyed coarse-grid vertex on the implicated edge')
    move = int(indices[0])
    touching = (faces == move).any(axis=1)
    if not touching.any():
        raise RuntimeError('The implicated source point has no visible triangles')

    lower, upper = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    ground, land, seabed = shoreline_meshes(lower, upper)
    connector = ground['SM_Coast_Connector_Provisional']
    low_z = sample_triangles(connector, LOW, tolerance=2 * PRECISION_M)
    low_xyz = np.column_stack((LOW, low_z))
    high_z = sample_triangles(xyz[faces], HIGH, tolerance=2 * PRECISION_M)
    tip_z = sample_triangles(xyz[faces], WEDGE_TIP[None, :], tolerance=2 * PRECISION_M)[0]
    if not np.isfinite(np.r_[low_z, high_z, tip_z]).all():
        raise RuntimeError('The three observed connector paths lost source support')

    raster = source_nodes()
    finite = np.isfinite(raster)
    supported = source_support(finite, lower, upper)
    shallow = source_support(finite & (raster <= coast.MAX_SOURCE_HEIGHT_M), lower, upper)
    occupied = shapely.union(land, seabed, grid_size=PRECISION_M)
    finite_gap = component_at_probe(shapely.difference(supported, occupied, grid_size=PRECISION_M))
    shallow_gap = component_at_probe(shapely.difference(shallow, occupied, grid_size=PRECISION_M))
    local_shore = contact(contact(finite_gap.boundary, land.boundary), shallow_gap.buffer(4.0))
    edges, counts = mesh_edges(faces)
    exposed = edges[(counts == 1) & (edges == move).any(axis=1)]
    exposed_lines = shapely.linestrings(xyz[exposed, :2])
    for edge in exposed_lines:
        if edge.difference(local_shore.buffer(TOLERANCE_M)).length > TOLERANCE_M:
            raise RuntimeError('The proposed endpoint also lies on an unrelated exposed land edge')

    affected = faces[touching]
    old_grades = grade(xyz, affected)
    before = xyz[affected]
    footprint = shapely.union_all(shapely.polygons(before[:, :, :2]), grid_size=PRECISION_M)
    chosen = None
    for millimeters in range(1, round(MAX_LOWERING_M * 1000) + 1):
        changed = xyz.copy()
        changed[move, 2] -= millimeters / 1000
        after = changed[affected]
        heights = sample_triangles(after, HIGH, tolerance=2 * PRECISION_M)
        heights = np.where(np.isfinite(heights), heights, high_z)
        high_xyz = np.column_stack((HIGH, heights))
        cross_grade, plane_error = triangle_profile(WEDGE_TIP, low_xyz, high_xyz, tip_z)
        new_grades = grade(changed, affected)
        if cross_grade > WEDGE_TARGET or plane_error > TOLERANCE_M:
            continue
        if ((old_grades <= MAX_GRADE) & (new_grades > MAX_GRADE)).any() or (
            new_grades[old_grades > MAX_GRADE] > old_grades[old_grades > MAX_GRADE] + 0.0004
        ).any():
            continue
        chosen = changed, millimeters, after, high_xyz, cross_grade, plane_error, new_grades
        break
    if chosen is None:
        raise RuntimeError('No permitted lowering satisfies the connector grade and original face constraints')
    changed, mm, after, high_xyz, cross_grade, plane_error, new_grades = chosen
    seam = changed_joins(footprint, before, after, ground, owner)
    distances = np.linalg.norm(HIGH - LOW, axis=1)
    earlier = np.abs(high_z - low_z) / distances
    later = np.abs(high_xyz[:, 2] - low_z) / distances
    if later.max() > MAX_GRADE:
        raise RuntimeError('At least one proven connector path still exceeds the grade limit')

    def input_record(path):
        with path.open('rb') as stream:
            return {'path': path.relative_to(coast.ROOT).as_posix(),
                    'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}

    result = {
        'source_mesh': input_record(original_path),
        'previous_coastal_regrade': input_record(reg_path),
        'fixed_connector': input_record(coast.DERIVED / V46_SURFACES['SM_Coast_Connector_Provisional']),
        'shared_tip_east_north_z_m': [*WEDGE_TIP, tip_z],
        'vertex_east_north_original_z_m': xyz[move].tolist(),
        'lowering_m': mm / 1000,
        'maximum_permitted_lowering_m': MAX_LOWERING_M,
        'low_anchors_east_north_z_m': low_xyz.tolist(),
        'high_anchors_after_east_north_z_m': high_xyz.tolist(),
        'old_path_grades': earlier.tolist(), 'revised_path_grades': later.tolist(),
        'maximum_wedge_grade': cross_grade,
        'maximum_planar_anchor_residual_m': plane_error,
        'modified_faces': len(affected),
        'max_source_face_grade_before': float(old_grades.max()),
        'max_source_face_grade_after': float(new_grades.max()),
        'retained_contacts': seam,
        'limitations': ('Tests the three proved edge-path conflicts in one connector wedge. '
                        'The full continuous bed requires a separate validation. '
                        'The existing fine and connector meshes retain their original geometry.'),
    }
    return changed, faces, result


def main():
    if OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    xyz, faces, report = analyze()
    OUTPUT.mkdir()
    with (OUTPUT / 'coast_5m_cutout.obj').open('x', encoding='ascii', newline='\n') as obj:
        obj.write('# Local easting, northing and height in meters. Provisional connector trial.\n')
        np.savetxt(obj, xyz, fmt='v %.6f %.6f %.6f')
        np.savetxt(obj, faces + 1, fmt='f %d %d %d')
    with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
