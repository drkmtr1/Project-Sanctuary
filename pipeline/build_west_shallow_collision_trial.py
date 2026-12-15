"""Derive a bounded collision-only surface from the verified west CUDEM bed."""

import argparse
import json

import numpy as np
import shapely

import build_west_inland_coverage_trial as west


east = west.east
DERIVED = east.coast.DERIVED
OUTPUT = DERIVED / 'noaa_west_shallow_collision_trial'
ORIGINAL_BED = DERIVED / 'noaa_cudem_9428/bay_seabed_10m.obj'
CUDEM_RASTER = east.ROOT / 'data/raw/noaa_cudem_9428/kailua_bay_window.tif'
CUDEM_MANIFEST = CUDEM_RASTER.with_name('kailua-bay-window-manifest.json')
COAST_WINDOW = (-1100., 580., -915., 742.)
MAX_DISTANCE_M = 10.
MAX_DEPTH_M = 1.25
JOIN_TOLERANCE_M = 1e-5
AREA_TOLERANCE_M2 = .001
PROBE = np.array([-970., 610.])


def read_local(path):
    vertices, faces = east.coast.read_mesh(path)
    triangles = vertices[faces]
    low, high = np.reshape(COAST_WINDOW, (2, 2))
    xy = triangles[:, :, :2]
    nearby = ((xy.min(axis=1) <= high + 1) & (xy.max(axis=1) >= low - 1)).all(axis=1)
    return triangles[nearby]


def clip_plane(triangle, threshold, keep_above):
    """Clip one planar face to one Z halfspace without changing its heights."""
    result = []
    if not len(triangle):
        return np.empty((0, 3))
    for a, b in zip(triangle, np.roll(triangle, -1, axis=0)):
        first = a[2] >= threshold if keep_above else a[2] <= threshold
        second = b[2] >= threshold if keep_above else b[2] <= threshold
        if first:
            result.append(a)
        if first != second:
            crossing = a + (b - a) * ((threshold - a[2]) / (b[2] - a[2]))
            crossing[2] = threshold
            result.append(crossing)
    return np.array(result).reshape(-1, 3)


def split_exact_faces(bed, allowance, candidate_indices):
    pieces, rejected_grade_area = [], 0.
    gridsize = east.PRECISION_M
    for index in candidate_indices:
        triangle = bed[index]
        wet = clip_plane(triangle, west.WATER_Z - MAX_DEPTH_M, keep_above=True)
        wet = clip_plane(wet, west.WATER_Z, keep_above=False)
        if len(wet) < 3:
            continue
        clipped = shapely.intersection(shapely.polygons(wet[:, :2]), allowance, grid_size=gridsize)
        for piece in east.coast.polygonal(clipped):
            if piece.area <= gridsize ** 2:
                continue
            if east.face_grades(triangle[None])[0] > east.MAX_GRADE:
                rejected_grade_area += piece.area
                continue
            for flat in shapely.get_parts(shapely.constrained_delaunay_triangles(piece)):
                xy = shapely.get_coordinates(flat)[:3]
                if len(xy) != 3 or shapely.area(flat) <= gridsize ** 2:
                    raise RuntimeError('Invalid shallow collision triangulation')
                gradient = np.linalg.solve(triangle[1:, :2] - triangle[:1, :2], triangle[1:, 2] - triangle[0, 2])
                z = triangle[0, 2] + (xy - triangle[0, :2]) @ gradient
                pieces.append(np.column_stack((xy, z)))
    if not pieces:
        raise RuntimeError('No covered, shallow verified bed faces qualified')
    return np.array(pieces), rejected_grade_area


def grade_and_join_audit(mesh, source_bed, land, pair):
    triangles = mesh[:, :, :2]
    z = mesh[:, :, 2]
    samples = np.vstack((mesh.reshape(-1, 3), mesh.mean(axis=1)))
    source = east.candidate_triangle_heights(source_bed, samples[:, :2])
    plane_error = float(np.abs(source - samples[:, 2, None]).max())
    grades = east.face_grades(mesh)
    if not np.isfinite(plane_error) or plane_error > JOIN_TOLERANCE_M:
        raise RuntimeError(f'The collision mesh departs from the exact rendered bed by {plane_error} m')
    deepest = float(west.WATER_Z - z.min())
    peak = float(grades.max())
    if deepest > MAX_DEPTH_M + west.XY_TOL or z.max() > west.WATER_Z + west.XY_TOL or peak > east.MAX_GRADE + .001:
        raise RuntimeError(f'Collision surface exceeds depth, height, or grade bounds: {deepest}, {z.max()}, {peak}')
    rim = np.unique(shapely.get_coordinates(shapely.segmentize(pair, .25)), axis=0)
    projected = east.candidate_triangle_heights(mesh, rim)
    expected = np.array([east.candidate_triangle_heights(m, rim) for m in land.values()])
    available = np.isfinite(projected).all(axis=1) & np.isfinite(expected[:, :, 0]).any(axis=0)
    if not available.all():
        raise RuntimeError('A proposed collision join has no retained source surface on both sides')
    if not len(rim):
        raise RuntimeError('The proposed shallow collision is disconnected from the west terrain')
    lo, hi = np.nanmin(expected[:, :, 0], axis=0), np.nanmax(expected[:, :, 1], axis=0)
    seam_error = float(np.abs(projected - np.column_stack((lo, hi))).max())
    if seam_error > JOIN_TOLERANCE_M:
        raise RuntimeError(f'A wet collision perimeter disagrees with existing physical land by {seam_error} m')
    return {'triangles': len(triangles), 'max_source_bed_plane_error_m': plane_error,
            'max_depth_m': deepest, 'elevation_range_m': [float(z.min()), float(z.max())],
            'peak_face_grade': peak, 'land_join_samples': len(rim), 'max_land_join_match_error_m': seam_error}


def analyze():
    prior_audit_path = west.OUTPUT / 'audit.json'
    prior = json.loads(prior_audit_path.read_text(encoding='utf-8'))
    if prior.get('status') != 'passed numerical guards' or prior.get('geometry_generated') is not True:
        raise RuntimeError('Requires a verified serialized west terrain and bed')
    cudem = json.loads(CUDEM_MANIFEST.read_text(encoding='utf-8'))
    if east.digest(CUDEM_RASTER) != cudem['sha256']:
        raise RuntimeError('Local CUDEM data do not match the acquisition manifest')
    bed_path = west.OUTPUT / 'retained_bed.obj'
    land_path = west.OUTPUT / 'restored_west_terrain.obj'
    bed = read_local(bed_path)
    original = read_local(ORIGINAL_BED)
    land_mesh = read_local(land_path)
    bounds = shapely.box(*COAST_WINDOW)
    original_footprint = west.footprint(original)
    bed_footprint = west.footprint(bed)
    outside_source = bed_footprint.intersection(bounds).difference(original_footprint).area
    if outside_source > AREA_TOLERANCE_M2:
        raise RuntimeError(f'Candidate bed extends {outside_source:.6f} m² beyond the audited CUDEM footprint')
    land, _, land_inputs = east.read_existing(COAST_WINDOW, east.COMBINED_LIPS)
    land.pop(west.BED, None)
    land_inputs = [row for row in land_inputs if row['actor'] != west.BED]
    land['West terrain repair'] = land_mesh
    terrain = shapely.union_all([west.footprint(m) for m in land.values()], grid_size=east.PRECISION_M)
    land_shape = west.footprint(land_mesh)
    seam = land_shape.boundary.intersection(bed_footprint.boundary).intersection(bounds)
    if seam.length < 1.:
        raise RuntimeError('The audited west land and bed no longer share a shoreline boundary')
    # Exclude any place land already provides a surface, even when bed is
    # buried there. The collider is rendered exclusively by the existing bed.
    allowance = seam.buffer(MAX_DISTANCE_M, quad_segs=24).intersection(bounds).intersection(original_footprint)
    allowance = shapely.difference(allowance, terrain, grid_size=east.PRECISION_M)
    face_xy = shapely.polygons(bed[:, :, :2])
    indices = np.flatnonzero(shapely.intersects(face_xy, allowance))
    triangles, rejected_grade_area = split_exact_faces(bed, allowance, indices)
    poly = west.footprint(triangles)
    components = east.coast.polygonal(poly)
    attached = [part for part in components if part.boundary.intersection(seam).length >= .25]
    if not attached:
        raise RuntimeError('No contiguous shallow collision component joins the restored terrain')
    foot = shapely.union_all(attached, grid_size=east.PRECISION_M)
    keep = shapely.covers(foot, shapely.points(triangles[:, :, :2].mean(axis=1)))
    triangles = triangles[keep]
    vertices, faces = east.mesh_from_triangles(triangles)
    collision = vertices[faces]
    footprint = west.footprint(collision)
    if footprint.symmetric_difference(foot).area > AREA_TOLERANCE_M2:
        raise RuntimeError('The collision triangulation and connected footprint differ')
    overlap = footprint.intersection(terrain).area
    self_overlap = float(shapely.area(shapely.polygons(collision[:, :, :2])).sum() - footprint.area)
    if overlap > AREA_TOLERANCE_M2 or abs(self_overlap) > AREA_TOLERANCE_M2:
        raise RuntimeError(f'Collision geometry overlaps existing land or itself ({overlap}, {self_overlap} m²)')
    if not allowance.buffer(west.XY_TOL).covers(footprint):
        raise RuntimeError('The collision mesh leaves its audited physical support or distance bound')
    pair = footprint.boundary.intersection(seam)
    report = grade_and_join_audit(collision, bed, land, pair)
    point = shapely.Point(PROBE)
    clearance = float(point.distance(footprint.boundary))
    if not footprint.covers(point) or clearance < .42:
        raise RuntimeError('The reported falling position does not have a 0.42 m clearance within the shallow trial')
    route_xy = np.column_stack((np.full(41, PROBE[0]), np.linspace(606., 616., 41)))
    route_terrain = [east.candidate_triangle_heights(m, route_xy)[:, 1] for m in land.values()]
    route_collision = east.candidate_triangle_heights(collision, route_xy)[:, 1]
    route = np.fmax.reduce([route_collision, *route_terrain])
    if not np.isfinite(route).all() or np.abs(np.diff(route) / .25).max() > east.MAX_GRADE:
        raise RuntimeError('The land-to-bed probe route fails footprint or sampled grade checks')
    # The exact source-no-data figure comes from the verified west audit.
    report.update({'status': 'passed numerical guards', 'collision_only': True,
                   'approximate_water_plane_m': west.WATER_Z, 'configured_depth_limit_m': MAX_DEPTH_M,
                   'max_allowed_distance_from_west_join_m': MAX_DISTANCE_M, 'bounds_east_north_m': footprint.bounds,
                   'coast_search_bounds_east_north_m': COAST_WINDOW, 'component_count': len(attached),
                   'collision_area_m2': footprint.area, 'existing_land_xy_overlap_m2': overlap,
                   'candidate_bed_beyond_original_source_area_m2': outside_source,
                   'west_bed_join_total_m': seam.length, 'west_bed_join_collided_m': pair.length,
                   'west_bed_join_uncollided_m': max(seam.length - pair.length, 0.),
                   'outer_collision_perimeter_m': footprint.length - pair.length,
                   'before_distance_depth_grade_candidate_area_m2': allowance.intersection(bed_footprint).area,
                   'steep_bed_area_excluded_m2': rejected_grade_area, 'disconnected_area_excluded_m2': poly.area - foot.area,
                   'north_source_edge_open_m': prior['unattached_perimeter_m'],
                   'north_source_edge_made_colliding_m': 0.,
                   'probe_local_east_north_m': PROBE.tolist(), 'probe_surface_z_m': float(east.candidate_triangle_heights(collision, PROBE[None])[0, 1]),
                   'probe_distance_to_collision_edge_m': clearance,
                   'probe_route_peak_sampled_grade': float(np.abs(np.diff(route) / .25).max()),
                   'inputs': [east.source_record(p) for p in (prior_audit_path, bed_path, land_path, ORIGINAL_BED, CUDEM_RASTER, CUDEM_MANIFEST)],
                   'land_actor_inputs': land_inputs,
                   'limitations': 'All added collision must be hidden and use complex-as-simple. Shallow floor only. Outside its edge there is no added collision or swimming. The southern inland channel is excluded. CUDEM local MSL and NOAA NAVD88 are not aligned. Source coverage does not establish Unreal traversal.'})
    return vertices, faces, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write the experimental collider only after all guards pass')
    args = parser.parse_args()
    if args.write and OUTPUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
    vertices, faces, report = analyze()
    report['geometry_generated'] = args.write
    if args.write:
        OUTPUT.mkdir()
        with (OUTPUT / 'west_shallow_collision.obj').open('x', encoding='ascii', newline='\n') as stream:
            stream.write('# Wading collision only: matches existing CUDEM render geometry. Local meters.\n')
            np.savetxt(stream, vertices, fmt='v %.6f %.6f %.6f')
            np.savetxt(stream, faces + 1, fmt='f %d %d %d')
        with (OUTPUT / 'audit.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
