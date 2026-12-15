"""Refine the E462 coast inset with pinned seams and preserved wave-band geometry."""

import argparse
import json

import numpy as np
import shapely

import build_e1045_inland_coverage_trial as terrain


OUTPUT = terrain.coast.DERIVED / 'noaa_m01_e462_dry_submeter_trial'
BOUNDS = (491., -146., 522., -116.)
WATER_M = .825
WAVE_ENVELOPE_M = .09625
MINIMUM_EDIT_PARENT_M = WATER_M + WAVE_ENVELOPE_M + .015
MAXIMUM_LIFT_M = .055
EVIDENCE = terrain.ROOT / 'reports/local/m01-e462-pale-strip-radeon/source-audit.json'


def edge_inventory(faces):
    directed = np.stack((faces, np.roll(faces, -1, axis=1)), axis=-1)
    unique, inverse, counts = np.unique(np.sort(directed, axis=-1).reshape(-1, 2), axis=0,
                                        return_inverse=True, return_counts=True)
    return unique, inverse.reshape(-1, 3), counts


def refine_faces(vertices, faces):
    edges, parent_edges, counts = edge_inventory(faces)
    xy = vertices[edges, :2]
    bounds = np.array(BOUNDS).reshape(2, 2)
    split = (counts == 2) & ((xy > bounds[0]) & (xy < bounds[1])).all(axis=(1, 2))
    mid_edges = edges[split]
    midpoint_indices = np.full(len(edges), -1, dtype=int)
    midpoint_indices[split] = len(vertices) + np.arange(len(mid_edges))
    mids = midpoint_indices[parent_edges]
    refined = np.concatenate((vertices, vertices[mid_edges].mean(axis=1)))
    parents = []
    children = []
    centres = []
    for parent, (original, inserted) in enumerate(zip(faces, mids)):
        if (inserted < 0).all():
            generated = [original]
        elif (inserted >= 0).all():
            a,b,c = original
            ab,bc,ca = inserted
            generated = [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        else:
            perimeter = [i for pair in zip(original, inserted) for i in pair if i >= 0]
            centre = len(refined) + len(centres)
            centres.append(original)
            generated = [(perimeter[i-1], point, centre) for i,point in enumerate(perimeter)]
        children.extend(generated)
        parents.extend([parent] * len(generated))
    centre_vertices = vertices[np.asarray(centres)].mean(axis=1)
    return (np.concatenate((refined, centre_vertices)), np.asarray(children), np.asarray(parents),
            counts, mid_edges, np.asarray(centres), split)


def native_samples(points):
    bounds = (min(points[:,0])-2., min(points[:,1])-2., max(points[:,0])+2., max(points[:,1])+2.)
    grid, complete, transform, _, provenance = terrain.read_native_source(bounds)
    col,row = np.floor((points - [transform.c, transform.f])/[transform.a, transform.e]).astype(int).T
    supported = complete[row,col]
    heights = np.full(len(points), np.nan)
    heights[supported] = terrain.native_heights(grid, complete, transform, points[supported])
    return heights, provenance


def compute_lift(vertices, faces, refined, mids, split, parent_edges, counts):
    original_count = len(vertices)
    indices = np.arange(original_count, original_count + len(mids))
    native_points = np.unique(np.r_[mids.ravel(), indices])
    native_height, provenance = native_samples(refined[native_points,:2])
    native = np.full(len(refined), np.nan)
    native[native_points] = native_height
    endpoints = native[mids].mean(axis=1)
    terrain_edge_residual = native[indices] - endpoints
    absolute_difference = native[indices] - refined[indices,2]

    edges_in_wet_faces = np.unique(parent_edges[vertices[faces,2].min(axis=1) <= MINIMUM_EDIT_PARENT_M])
    dry_attachment = ~np.isin(np.flatnonzero(split), edges_in_wet_faces)
    open_vertices = np.unique(edge_inventory(faces)[0][counts == 1])
    away_from_open_edge = ~np.isin(mids, open_vertices).any(axis=1)
    point_min, point_max = np.array(BOUNDS).reshape(2, 2)
    xy = refined[indices,:2]
    margin = np.minimum(xy-point_min, point_max-xy).min(axis=1)
    feather = np.clip(margin/3.,0.,1.) * np.clip((refined[indices,2] - MINIMUM_EDIT_PARENT_M)/.16,0.,1.)
    raw = np.minimum(np.maximum(terrain_edge_residual * .78, 0.), np.maximum(absolute_difference, 0.))
    allowed = dry_attachment & away_from_open_edge & np.isfinite(raw)
    lifts = np.zeros(len(refined))
    lifts[indices[allowed]] = np.minimum(raw[allowed], MAXIMUM_LIFT_M) * feather[allowed]
    return lifts, native, provenance, int(allowed.sum())


def contour(triangles, level):
    heights = triangles[:,:,2]
    across = (heights.min(axis=1) < level) & (heights.max(axis=1) >= level)
    triangles = triangles[across]
    ends = np.roll(triangles, -1, axis=1)
    crossing = (triangles[:,:,2] < level) != (ends[:,:,2] < level)
    a,b = triangles[crossing], ends[crossing]
    fraction = (level-a[:,2])/(b[:,2]-a[:,2])
    xy = a[:,:2] + fraction[:,None]*(b[:,:2]-a[:,:2])
    endpoints = xy.reshape(-1,2,2)
    segments = shapely.linestrings(endpoints[np.linalg.norm(endpoints[:,1]-endpoints[:,0],axis=1) > 1e-8])
    return shapely.union_all(segments, grid_size=1e-8)


def verify(vertices, faces, refined, children, parents, lifts, native, edge_count):
    coarse_grades = terrain.face_grades(vertices[faces])
    limit = np.maximum(coarse_grades[parents], .50)
    scale = 1.
    indices = np.flatnonzero(lifts > 0.)
    if not len(indices):
        raise RuntimeError('There is no dry, supported native detail to test')
    for _ in range(10):
        candidate = refined.copy()
        candidate[:,2] += np.round(scale*lifts, 6)
        grades = terrain.face_grades(candidate[children])
        if (grades <= limit + 1e-6).all():
            break
        scale /= 2.
    else:
        raise RuntimeError('Adding native detail would introduce a steep face')
    changes = candidate[:,2] - refined[:,2]
    moved = changes > 0.
    if np.array_equal(candidate, refined) or not np.array_equal(vertices, candidate[:len(vertices)]):
        raise RuntimeError('Expected a nonempty refinement with every old vertex fixed')
    if not np.isfinite(native[moved]).all() or np.any(candidate[moved,2] > native[moved] + 1e-6):
        raise RuntimeError('Detailed surface leaves its measured source bounds')
    if changes.max() > MAXIMUM_LIFT_M + 1e-6 or changes.min() < -1e-9:
        raise RuntimeError('Detailed surface violates the maximum lift')
    changed_parent = np.unique(parents[moved[children].any(axis=1)])
    if vertices[faces[changed_parent],2].min() <= MINIMUM_EDIT_PARENT_M:
        raise RuntimeError('A wave-band triangle would move')
    original_edges, _, _ = edge_inventory(faces)
    new_edges, _, new_counts = edge_inventory(children)
    if new_counts.max() > 2 or not np.array_equal(original_edges[edge_count == 1], new_edges[new_counts == 1]):
        raise RuntimeError('Refinement introduced a topological gap or changed an open edge')
    original_area = shapely.union_all(shapely.polygons(vertices[faces][:, :, :2]))
    new_area = shapely.union_all(shapely.polygons(candidate[children][:, :, :2]))
    area_change = float(original_area.symmetric_difference(new_area).area)
    if area_change > .000001:
        raise RuntimeError('Refinement alters the projected mesh footprint')
    low, high = np.array(BOUNDS).reshape(2,2)
    coarse = vertices[faces]
    local = ((coarse[:,:,:2].min(axis=1) <= high) & (coarse[:,:,:2].max(axis=1) >= low)).all(axis=1)
    results = {}
    for phase_level in [WATER_M-WAVE_ENVELOPE_M, .775, WATER_M, .875, WATER_M+WAVE_ENVELOPE_M]:
        original = contour(coarse[local],phase_level)
        changed = contour(candidate[children[local[parents]]],phase_level)
        drift = float(original.hausdorff_distance(changed))
        if not np.isfinite(drift) or drift > .00001:
            raise RuntimeError(f'Protected water contour at {phase_level} m was moved')
        results[str(phase_level)] = dict(hausdorff_m=drift, length_before_m=original.length, length_after_m=changed.length)
    altered = moved[children].any(axis=1)
    normals = np.unique(children[altered])
    audit = {'source_lift_scale': scale, 'lifted_new_vertices': int(moved.sum()), 'largest_lift_m': float(changes.max()),
             'first_moved_parent_minimum_height_m': float(vertices[faces[changed_parent],2].min()),
             'native_error_before_after_m': [float(np.mean(native[moved]-geom[moved,2])) for geom in (refined,candidate)],
             'changed_parent_count': len(changed_parent), 'changed_child_count': int(altered.sum()),
             'all_original_vertex_positions_retained': True, 'retained_open_edges': int((edge_count == 1).sum()),
             'xy_footprint_difference_m2': area_change, 'new_faces_above_half_grade': 0,
             'water_contour_tests': results}
    return candidate, normals, audit


def inspect_warm_rays(vertices, faces, parents, candidate, refined, children):
    root = json.loads(EVIDENCE.read_text(encoding='utf-8'))
    samples = [row for row in root['fixed_view_trace_samples'] if row['warm_pixel']
               and row['top_runtime']['label'] == 'SM_Coast_1m_Provisional']
    positions = np.array([row['top_runtime']['hit'] for row in samples])
    source = vertices[faces]
    ix,jx = shapely.STRtree(shapely.polygons(source[:,:,:2])).query(shapely.points(positions[:,:2]), predicate='intersects')
    if len(ix) != len(samples) or len(np.unique(ix)) != len(samples):
        raise RuntimeError('Cannot identify one installed parent face for each warm sample')
    elevations = terrain.candidate_triangle_heights(candidate[children], positions[:,:2])[:,1]
    before = terrain.candidate_triangle_heights(refined[children], positions[:,:2])[:,1]
    if np.abs(positions[:,2]-before).max() > .008:
        raise RuntimeError('Recovered mesh does not match the measured Unreal geometry')
    by_index = np.empty(len(samples), dtype=int)
    by_index[ix] = jx
    report=[]
    for i,j in enumerate(by_index):
        z = source[j,:,2]
        report.append(dict(position_e_n_z_m=positions[i].tolist(),
                           parent_height_range_m=[float(z.min()),float(z.max())],
                           native_navd88_height_m=samples[i]['native_navd88_height_m'],
                           intersects_wave_band=bool(z.min() <= WATER_M+WAVE_ENVELOPE_M and z.max() >= WATER_M-WAVE_ENVELOPE_M),
                           lift_at_triangle_m=float(elevations[i]-before[i]),
                           new_faces_on_parent=int(np.count_nonzero(parents == j))))
    return report


def write_mesh(path, vertices, faces):
    with path.open('x',encoding='ascii') as stream:
        for x,y,z in vertices:
            stream.write(f'v {x:.9f} {y:.9f} {z:.9f}\n')
        for a,b,c in faces + 1:
            stream.write(f'f {a} {b} {c}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    vertices,faces = terrain.coast.read_mesh(terrain.COMBINED_LIPS)
    refined, children, parents, edge_count, mid_edges, centres, split = refine_faces(vertices,faces)
    _, parent_edges, _ = edge_inventory(faces)
    lift, native, provenance, supported_mids = compute_lift(vertices, faces, refined, mid_edges, split, parent_edges, edge_count)
    trial, normals, audit = verify(vertices, faces, refined, children, parents, lift, native, edge_count)
    audit.update(status='passed numerical guards', bounds_east_north_m=BOUNDS,
        parent_source=terrain.source_record(terrain.COMBINED_LIPS), native_source=provenance,
        eligible_native_midpoints=supported_mids, original_vertices=len(vertices), refined_vertices=len(refined),
        original_triangles=len(faces), refined_triangles=len(children),
        warm_strip_rays=inspect_warm_rays(vertices, faces, parents, trial, refined, children),
        gate='Tested full approximate wave-height interval and all original positions/open edges fixed. '
             'Only additional dry samples above the visible crest may rise toward the native elevation; '
             'the native sub-meter relief is relative to its local planar cell and is not a tidal datum transform.')
    if args.write:
        OUTPUT.mkdir()
        write_mesh(OUTPUT/'coplanar.obj', refined, children)
        write_mesh(OUTPUT/'dry-detail.obj', trial, children)
        audit['outputs'] = {name: terrain.source_record(OUTPUT/f'{name}.obj') for name in ['coplanar','dry-detail']}
        (OUTPUT/'normal-map.json').write_text(json.dumps({
            'original_vertices': len(vertices), 'midpoint_endpoints': mid_edges.tolist(),
            'transition_centres': centres.tolist(), 'refresh_detail_normals': normals.tolist(),
        }),encoding='utf-8')
        (OUTPUT/'audit.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
