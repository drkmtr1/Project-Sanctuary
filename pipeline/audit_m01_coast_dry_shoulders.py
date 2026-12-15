"""Measure source-excess dry shoulder grades across the installed 1 m shoreline mesh."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import shapely

import build_m01_dry_berm_trial as local_trial


terrain = local_trial.terrain
route = local_trial.route
OUTPUT = route.ROOT / 'reports/local/m01-coast-dry-shoulders-audit.json'
MIN_GRADE = .70
SOURCE_MILD_GRADE = .70
MIN_GRADE_EXCESS = .20
STRONG_AREA_FRACTION = .65
DRY_GUARD_M = local_trial.DRY_MINIMUM_M + local_trial.MAX_DELTA_M
MAX_BERM_M = 6.50
SHORE_BAND_M = 45.
CREST_M = .92125


def water_contour(triangles):
    below = triangles[:, :, 2] <= route.APPROXIMATE_WATER_M
    crossing = (below.any(axis=1) & ~below.all(axis=1))
    triangles = triangles[crossing]
    below = below[crossing]
    other = np.roll(triangles, -1, axis=1)
    crossing_edges = below != np.roll(below, -1, axis=1)
    start, end = triangles[crossing_edges], other[crossing_edges]
    t = (route.APPROXIMATE_WATER_M - start[:, 2]) / (end[:, 2] - start[:, 2])
    xy = start[:, :2] + t[:, None] * (end - start)[:, :2]
    segments = xy.reshape(-1, 2, 2)
    return shapely.linestrings(segments[np.linalg.norm(segments[:, 1] - segments[:, 0], axis=1) > 1e-9])


def native_intersections(triangles, grid, complete, local):
    """Intersect each candidate face with its exact native half-meter source triangles."""
    xy = triangles[:, :, :2]
    raster_xy = (xy - [local.c, local.f]) / [local.a, local.e]
    lo, hi = np.floor(raster_xy.min(axis=1)).astype(int), np.floor(raster_xy.max(axis=1)).astype(int)
    cell_count = np.prod(hi - lo + 1, axis=1)
    if np.any(cell_count > 25):
        raise RuntimeError('Unexpected face span for the installed one-meter mesh')
    owner = np.repeat(np.arange(len(triangles)), cell_count)
    local_index = np.arange(len(owner)) - np.repeat(np.cumsum(cell_count) - cell_count, cell_count)
    width = (hi - lo + 1)[owner, 0]
    cells = lo[owner] + np.column_stack((local_index % width, local_index // width))
    col, row = cells.T
    if (min(row.min(), col.min()) < 0 or row.max() >= complete.shape[0] or col.max() >= complete.shape[1]):
        raise RuntimeError('Source read window did not enclose the candidate face intervals')
    known = complete[row, col]
    col, row, owner = col[known], row[known], owner[known]
    east, north = local * (col, row)
    w, h = local.a, local.e
    nw = np.column_stack((east, north, grid[row, col]))
    ne = np.column_stack((east + w, north, grid[row, col + 1]))
    sw = np.column_stack((east, north + h, grid[row + 1, col]))
    se = np.column_stack((east + w, north + h, grid[row + 1, col + 1]))
    native = np.concatenate((np.stack((nw, ne, sw), axis=1), np.stack((se, sw, ne), axis=1)))
    owner = np.tile(owner, 2)
    crop = shapely.intersection(shapely.polygons(native[:, :, :2]), shapely.polygons(xy[owner]))
    area = shapely.area(crop)
    selected = area > 1e-9
    return owner[selected], area[selected], native[selected]


def edge_groups(indices, faces):
    """Group adjacent nominated faces by shared mesh edges."""
    nominated = faces[indices]
    edge_owner = defaultdict(list)
    for face_id, a, b, c in zip(indices.tolist(), *nominated.T.tolist()):
        for i, j in ((a, b), (b, c), (a, c)):
            edge_owner[min(i, j), max(i, j)].append(face_id)
    adjacent = defaultdict(set)
    for owners in edge_owner.values():
        for index in owners:
            adjacent[index].update(owners)
    remaining = set(indices.tolist())
    while remaining:
        front = [min(remaining)]
        group = []
        while front:
            index = front.pop()
            if index in remaining:
                remaining.remove(index)
                group.append(index)
                front.extend(sorted(adjacent[index] & remaining))
        yield np.asarray(sorted(group))


def data_context():
    berm_audit = json.loads((local_trial.DESTINATION / 'audit.json').read_text(encoding='utf-8'))
    source_mesh = route.RECEIVERS[local_trial.ASSET]
    if (berm_audit['status'] != 'passed numerical guards' or terrain.digest(route.MAP) != berm_audit['map_sha256']
            or terrain.digest(source_mesh) != berm_audit['input_mesh']['sha256']
            or terrain.digest(route.ROOT / berm_audit['output']['path']) != berm_audit['output']['sha256']):
        raise RuntimeError('Use the exact audited map, installed mesh and preserved local shoulder trial')
    xyz, faces = terrain.coast.read_mesh(source_mesh)
    earlier, earlier_faces = terrain.coast.read_mesh(route.ROOT / berm_audit['output']['path'])
    if not np.array_equal(earlier_faces, faces) or not np.array_equal(earlier[:, :2], xyz[:, :2]):
        raise RuntimeError('Earlier shoulder trial does not share the installed footprint')
    bounds = np.r_[xyz[:, :2].min(axis=0) - 2., xyz[:, :2].max(axis=0) + 2.]
    search = shapely.box(*bounds)
    inventory = json.loads(route.INVENTORY.read_text(encoding='utf-8'))
    receivers, receiver_inputs, props = route.active_receivers(search, inventory)
    terrain_polygons = [shapely.polygons(mesh[:, :, :2]) for label, mesh in receivers.items() if label != local_trial.ACTOR]
    constraints = shapely.union_all(np.concatenate([*terrain_polygons, np.asarray([p for _, p in props], dtype=object)]),
                                   grid_size=terrain.PRECISION_M)
    route_audit = json.loads(route.OUTPUT.read_text(encoding='utf-8'))
    corridor = shapely.LineString(route_audit['waypoints_east_north_m']).buffer(route_audit['centerline_clearance_m'])
    grid, complete, transform, source_support, source = terrain.read_native_source(bounds)
    return {'xyz': xyz, 'faces': faces, 'earlier_changed': np.abs(earlier[:, 2] - xyz[:, 2]) > 1e-6,
            'candidate': berm_audit['input_mesh'], 'map_sha256': berm_audit['map_sha256'],
            'grid': grid, 'complete': complete, 'transform': transform, 'support': source_support,
            'source': source, 'receivers': receivers, 'receiver_inputs': receiver_inputs, 'props': props,
            'constraints': constraints, 'corridor': corridor, 'bounds': bounds}


def protection(context, areas, face_min, *, zone):
    xyz, faces = context['xyz'], context['faces']
    edges, count = local_trial.mesh_edges(faces)
    boundary = np.zeros(len(xyz), dtype=bool)
    boundary[edges[count != 2]] = True
    pinned_edges = boundary[faces].any(axis=1)
    flags = {'open_or_nonmanifold_edge': pinned_edges,
             'water_or_low_freeboard': face_min < DRY_GUARD_M,
             'earlier_validated_trial': context['earlier_changed'][faces].any(axis=1)}
    for key, other, distance in [('other_surface_or_prop', context['constraints'], .10),
                                  ('certified_route', context['corridor'], .10)]:
        flags[key] = np.zeros(len(faces), dtype=bool)
        flags[key][zone] = shapely.dwithin(areas[zone], other, distance)
    flags['missing_complete_native_support'] = np.zeros(len(faces), dtype=bool)
    flags['missing_complete_native_support'][zone] = ~shapely.covered_by(areas[zone],
        context['support'].buffer(2 * terrain.PRECISION_M))
    return flags


def analyze():
    context = data_context()
    xyz, faces = context['xyz'], context['faces']
    triangles = xyz[faces]
    polygons = shapely.polygons(triangles[:, :, :2])
    area = shapely.area(polygons)
    grades = terrain.face_grades(triangles)
    low, high = triangles[:, :, 2].min(axis=1), triangles[:, :, 2].max(axis=1)
    dry = (low >= DRY_GUARD_M) & (high <= MAX_BERM_M)
    examined = np.flatnonzero((grades >= MIN_GRADE) & (low >= CREST_M + .05) & (high <= MAX_BERM_M))
    contour = np.concatenate([water_contour(mesh) for mesh in context['receivers'].values() if len(mesh)])
    if not len(contour):
        raise RuntimeError('No approximate waterline could be derived from the installed candidate meshes')
    pairs, nearest_distance = shapely.STRtree(contour).query_nearest(polygons[examined], all_matches=False, return_distance=True)
    distance = np.full(len(examined), np.inf)
    distance[pairs[0]] = nearest_distance
    owner, pieces, native = native_intersections(triangles[examined], context['grid'], context['complete'], context['transform'])
    source_grade = terrain.face_grades(native)
    known = np.bincount(owner, weights=pieces, minlength=len(examined))
    has_coverage = known >= area[examined] - 1e-7
    if np.any(known > area[examined] + 1e-7):
        raise RuntimeError('The native comparison overlaps itself')
    gentle = (source_grade <= SOURCE_MILD_GRADE) & (grades[examined[owner]] - source_grade >= MIN_GRADE_EXCESS)
    excess = np.bincount(owner, weights=pieces * gentle, minlength=len(examined)) / area[examined]
    native_steep = np.bincount(owner, weights=pieces * (source_grade > local_trial.WALK_LIMIT),
                               minlength=len(examined)) / area[examined]
    native_below_crest = np.bincount(owner, weights=pieces * (native[:, :, 2].min(axis=1) <= CREST_M),
                                     minlength=len(examined)) > 1e-8
    mean_native = np.bincount(owner, weights=pieces * source_grade, minlength=len(examined)) / np.maximum(known, 1e-12)
    shore = distance <= SHORE_BAND_M
    strong = has_coverage & (excess >= STRONG_AREA_FRACTION)
    nominated = examined[strong & shore]
    zones = np.zeros(len(faces), dtype=bool)
    # Any possible blend incident face must pass the same protection audit, including the transition ring.
    if len(nominated):
        mesh_zone = shapely.STRtree(polygons).query(polygons[nominated], predicate='dwithin', distance=local_trial.EDIT_RADIUS_M + 1.5)[1]
        zones[np.unique(mesh_zone)] = True
    protected = protection(context, polygons, low, zone=zones)
    protected['native_may_reach_approximate_crest'] = np.zeros(len(faces), dtype=bool)
    protected['native_may_reach_approximate_crest'][examined] = native_below_crest
    union = np.logical_or.reduce(list(protected.values()))
    vert_fixed = np.zeros(len(xyz), dtype=bool)
    vert_fixed[faces[union]] = True
    fully_excluded = union | vert_fixed[faces].all(axis=1)
    eligible = nominated[~fully_excluded[nominated]]
    relative = np.full(len(faces), -1, dtype=int)
    relative[examined] = np.arange(len(examined))

    def tally(ids):
        return {'faces': len(ids), 'plan_area_m2': float(area[ids].sum())}

    grouping = []
    for ids in edge_groups(nominated, faces):
        coords = triangles[ids, :, :2].reshape(-1, 2)
        bounds = np.r_[coords.min(axis=0), coords.max(axis=0)]
        eligible_group = ids[~fully_excluded[ids]]
        grouping.append({**tally(ids), 'face_indices': ids.tolist(), 'eligible_face_indices': eligible_group.tolist(),
                         'bounds_east_north_m': bounds.tolist(), 'max_installed_grade': float(grades[ids].max()),
                         'closest_nominal_waterline_m': float(distance[relative[ids]].min())})
    grouping.sort(key=lambda item: (-item['plan_area_m2'], item['face_indices'][0]))
    observed = {}
    source_rays = json.loads((local_trial.sightlines.REPORTS / 'm01-dry-berm-source-audit.json').read_text(encoding='utf-8'))
    for view, data in source_rays['views'].items():
        rows = [row for row in data['rays'] if row.get('actor') == local_trial.ACTOR]
        samples = shapely.points(np.asarray([row['east_north_z_m'][:2] for row in rows]))
        sample_id, face_id = shapely.STRtree(polygons).query(samples, predicate='covered_by')
        observed[view] = [{'pixel_xy': rows[i]['pixel_xy'], 'face_index': int(j), 'examined': bool(relative[j] >= 0),
                           'strong_excess_fraction': float(excess[relative[j]]) if relative[j] >= 0 else None,
                           'source_required_protection': [rule for rule, blocked in protected.items() if blocked[j]],
                           'nominated': int(j) in nominated} for i, j in zip(sample_id, face_id)]
    report = {'status': 'read-only terrain audit', 'installed_mesh': context['candidate'], 'map_sha256': context['map_sha256'],
              'source': context['source'], 'local_input_window_m': context['bounds'].tolist(),
              'method': {'minimum_installed_grade': MIN_GRADE, 'max_native_mild_grade': SOURCE_MILD_GRADE,
                         'minimum_grade_excess': MIN_GRADE_EXCESS, 'strong_area_fraction': STRONG_AREA_FRACTION,
                         'coastal_analysis_distance_m': SHORE_BAND_M, 'dry_freeboard_guard_height_m': DRY_GUARD_M,
                         'maximum_berm_height_m': MAX_BERM_M, 'wave_crest_approximate_z_m': CREST_M},
              'mesh_total': tally(np.arange(len(faces))), 'fully_dry_height_band': tally(np.flatnonzero(dry)),
              'screened_steep': tally(examined), 'screened_within_nominal_shore_band': tally(examined[shore]),
              'screened_missing_source_within_band': tally(examined[shore & ~has_coverage]),
              'source_supported_steep_majority_within_band': tally(examined[shore & has_coverage & (native_steep >= .50)]),
              'mixed_excess_20_to_65_percent_within_band': tally(examined[shore & has_coverage & (excess >= .2) & ~strong]),
              'strong_excess_all_mesh': tally(examined[strong]), 'strong_excess_within_band': tally(nominated),
              'strong_excess_open_to_bounded_trial': tally(eligible),
              'strong_excess_edit_exclusions': {key: tally(nominated[blocked[nominated]]) for key, blocked in protected.items()},
              'strong_excess_all_three_vertices_pinned': tally(nominated[vert_fixed[faces[nominated]].all(axis=1)]),
              'strong_groups': grouping, 'original_view_rays': observed,
              'face_samples': [{'face_index': int(idx), 'center_east_north_m': triangles[idx, :, :2].mean(axis=0).tolist(),
                                'distance_to_nominal_waterline_m': float(distance[i]), 'installed_grade': float(grades[idx]),
                                'native_area_mean_grade': float(mean_native[i]), 'strong_excess_area_fraction': float(excess[i]),
                                'native_unwalkable_area_fraction': float(native_steep[i]),
                                'editable_vertices': faces[idx, ~vert_fixed[faces[idx]]].tolist()}
                               for i, idx in enumerate(examined) if strong[i] and shore[i]],
              'limitations': 'Exact plan-area overlap with planar native half-meter triangles. Grade comparison alone is not a visual defect classification. '
                             'Nominal water contour uses mechanically collidable terrain and an untransformed project plane. '
                             'This audit covers the single installed 1 m mesh and excludes wider coast and water shading. Exclusion categories can overlap.'}
    return report, context, {'eligible': eligible, 'protected_vertices': vert_fixed, 'polygons': polygons, 'areas': area,
                            'grades': grades, 'protected_faces': union}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report, _, _ = analyze()
    if args.write:
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps({key: value for key, value in report.items() if key not in
                      ('installed_mesh', 'source', 'strong_groups', 'original_view_rays', 'face_samples')}, indent=2))
    print(f'{len(report["strong_groups"])} edge-connected groups above the strong-excess threshold')


if __name__ == '__main__':
    main()
