"""Test whether the naturally bounded NOAA 10335 opening can be filled safely."""

import argparse
from contextlib import ExitStack
import hashlib
import json

import numpy as np
from pyproj import CRS, Transformer
import rasterio
from affine import Affine
from rasterio.features import rasterize, shapes
from rasterio.merge import merge
import shapely
from shapely.geometry import shape

from build_e760_inland_lip_trial import SLOPE_TOLERANCE, gradients, project_heights
from build_lanikai_route_bed_replacement import MAX_GRADE, PRECISION_M, V46_SURFACES, coast, land_overlap_audit
from build_open_shore_continuous_trial import OUTPUT as CONTINUOUS


ROOT = coast.ROOT
MANIFEST = ROOT / 'data/raw/noaa_10335/aoi-manifest.json'
COUPLED = CONTINUOUS.with_name(CONTINUOUS.name + '_coupled')
COMBINED_LIPS = coast.DERIVED / 'noaa_continuous_coast_walkable_lips_trial_combined' / 'coast_1m_inset.obj'
OUTPUT = coast.DERIVED / 'noaa_e1045_inland_coverage_trial'
SOURCE_RESOLUTION = 0.5
SEARCH = (-1100., -1220., 1240., -225.)
SEED = (1045., -350.)
EAST_NORTH_ORIGIN = 'EPSG:6634'
JOIN_ERROR_M = 0.00001
BED_ACTOR = 'CUDEM seabed - provisional'
STEEP_GRADE = 1.0
JOIN_BAND_M = 2.
INTERIOR_ADJUSTMENT_CAP_M = 0.35
CLOSURE_RINGS = 2


def mesh_from_triangles(triangles):
    xyz = np.round(triangles, 6)
    vertices, index = np.unique(xyz.reshape(-1, 3), axis=0, return_inverse=True)
    faces = index.reshape(-1, 3)
    v = vertices[faces, :2]
    determinant = ((v[:, 1, 0] - v[:, 0, 0]) * (v[:, 2, 1] - v[:, 0, 1])
                   - (v[:, 1, 1] - v[:, 0, 1]) * (v[:, 2, 0] - v[:, 0, 0]))
    if (np.abs(determinant) < 1e-12).any():
        raise RuntimeError('Refusing degenerate terrain triangles')
    faces[determinant < 0] = faces[determinant < 0][:, [0, 2, 1]]
    return vertices, faces


def face_grades(triangles):
    return np.linalg.norm(np.linalg.solve(triangles[:, 1:, :2] - triangles[:, :1, :2],
                                          (triangles[:, 1:, 2] - triangles[:, :1, 2])[..., None])[..., 0], axis=1)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_record(path):
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': digest(path)}


def read_native_source(search):
    config = ROOT / 'config/aoi.json'
    origin = Transformer.from_crs('EPSG:4326', EAST_NORTH_ORIGIN, always_xy=True).transform(
        *json.loads(config.read_text(encoding='utf-8'))['origin_lon_lat'])
    x0, y0, x1, y1 = np.asarray(search) + np.tile(origin, 2)
    # All intersecting tiles must align with the native half-meter grid.
    bounds = (np.floor(x0 * 2) / 2, np.floor(y0 * 2) / 2, np.ceil(x1 * 2) / 2, np.ceil(y1 * 2) / 2)
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if manifest['source'] != 'NOAA 10335' or manifest['raster_crs'] != EAST_NORTH_ORIGIN:
        raise RuntimeError('Source manifest is not the target NOAA 10335 DEM')
    sources = []
    tile_inputs = []
    with ExitStack() as stack:
        for tile in manifest['tiles']:
            path = ROOT / tile['path']
            src = stack.enter_context(rasterio.open(path))
            l, b, r, t = src.bounds
            if l >= bounds[2] or r <= bounds[0] or b >= bounds[3] or t <= bounds[1]:
                continue
            crs = CRS.from_wkt(src.crs.to_wkt())
            horizontal = crs.sub_crs_list[0] if crs.is_compound else crs
            if horizontal.to_epsg() != 6634 or src.res != (SOURCE_RESOLUTION, SOURCE_RESOLUTION):
                raise RuntimeError(f'Unexpected CRS or resolution in {path.name}')
            if src.transform.b or src.transform.d or l % SOURCE_RESOLUTION or t % SOURCE_RESOLUTION:
                raise RuntimeError(f'{path.name} is off the native grid')
            record = source_record(path)
            if record['sha256'] != tile['sha256']:
                raise RuntimeError(f'{path.name} does not match full-AOI provenance')
            tile_inputs.append({**record, 'bounds_epsg6634_m': src.bounds})
            sources.append(src)
        if not sources:
            raise RuntimeError('The full-AOI manifest has no tile intersecting the search')
        grid, transform = merge(sources, bounds=bounds, res=SOURCE_RESOLUTION, nodata=-9999., masked=True)
    heights = grid[0].data
    valid = ~np.ma.getmaskarray(grid[0]) & np.isfinite(heights)
    complete = valid[:-1, :-1] & valid[:-1, 1:] & valid[1:, :-1] & valid[1:, 1:]
    local = Affine.translation(-origin[0], -origin[1]) * transform * Affine.translation(.5, .5)
    support = shapely.union_all([shape(poly) for poly, _ in shapes(complete.astype(np.uint8),
                                                                 mask=complete, transform=local)],
                                grid_size=PRECISION_M)
    report = {'manifest': source_record(MANIFEST), 'project_origin': source_record(config),
              'horizontal_crs': EAST_NORTH_ORIGIN, 'source_vertical_datum': manifest['vertical_datum'],
              'native_sample_spacing_m': SOURCE_RESOLUTION, 'tiles': tile_inputs,
              'source_read_bounds_epsg6634_m': bounds, 'valid_native_samples_in_read_window': int(valid.sum()),
              'complete_cells_in_read_window': int(complete.sum())}
    return heights, complete, local, support, report


def read_existing(search, fine_path):
    inventory = {**V46_SURFACES, 'SM_Coast_1m_Provisional': fine_path,
                 'SM_Beach_5m_Cutout': COUPLED / 'coast_5m_cutout.obj',
                 'CUDEM seabed - provisional': COUPLED / 'retained_bed.obj',
                 'Temporary continuous shoreline': COUPLED / 'continuous_bed.obj',
                 'Combined shoreline replacement':
                     'noaa_lanikai_route_bed_replacement_trial_coast_gaps/lanikai_route_replacement.obj'}
    low, high = np.asarray(search).reshape(2, 2)
    terrains = {}
    footprints = {}
    provenance = []
    for actor, relative in inventory.items():
        path = coast.DERIVED / relative
        xyz, faces = coast.read_mesh(path)
        xy = xyz[faces, :2]
        local = ((xy.min(axis=1) <= high + 1) & (xy.max(axis=1) >= low - 1)).all(axis=1)
        if local.any():
            terrains[actor] = xyz[faces[local]]
            footprints[actor] = shapely.union_all(shapely.polygons(xy[local]), grid_size=PRECISION_M)
        provenance.append({'actor': actor, 'local_faces': int(local.sum()), **source_record(path)})
    return terrains, footprints, provenance


def opening_component(occupied, source_support, search, seed):
    window = shapely.box(*search)
    finite_area = shapely.intersection(window, source_support, grid_size=PRECISION_M)
    openings = shapely.difference(finite_area, occupied, grid_size=PRECISION_M)
    pieces = coast.polygonal(openings)
    matching = [piece for piece in pieces if piece.covers(shapely.Point(seed))]
    if len(matching) != 1:
        nearest = sorted((part.distance(shapely.Point(seed)), part.area, part.bounds) for part in pieces)[:5]
        raise RuntimeError(f'The branch seed does not locate one uncovered native component: {nearest}')
    target = matching[0]
    contact = shapely.intersection(target.boundary, occupied.boundary, grid_size=PRECISION_M)
    report = {'area_m2': target.area, 'bounds_east_north_m': target.bounds,
              'perimeter_m': target.length, 'retained_actor_contact_m': contact.length,
              'read_window_contact_m': target.boundary.intersection(window.boundary).length,
              'finite_source_edge_contact_m': target.boundary.intersection(source_support.boundary).length,
              'area_outside_finite_source_m2': target.difference(source_support).area}
    return target, contact, report


def candidate_triangle_heights(triangles, xy):
    shapes_xy = shapely.polygons(triangles[:, :, :2])
    ix, tri = shapely.STRtree(shapes_xy).query(shapely.points(xy), predicate='dwithin', distance=2 * PRECISION_M)
    selected = triangles[tri]
    slopes = np.linalg.solve(selected[:, 1:, :2] - selected[:, :1, :2],
                             (selected[:, 1:, 2] - selected[:, :1, 2])[..., None])[..., 0]
    z = selected[:, 0, 2] + np.einsum('ij,ij->i', xy[ix] - selected[:, 0, :2], slopes)
    low, high = np.full((2, len(xy)), np.nan)
    np.fmin.at(low, ix, z)
    np.fmax.at(high, ix, z)
    return np.column_stack((low, high))


def candidate_height_ranges(terrains, xy):
    ranges = candidate_triangle_heights(np.concatenate(list(terrains.values())), xy)
    if not np.isfinite(ranges).all():
        raise RuntimeError(f'{np.count_nonzero(~np.isfinite(ranges[:, 0]))} contact samples have no candidate terrain')
    return ranges.T


def native_heights(grid, complete, local, xy):
    """Evaluate the measured half-meter grid using its two planar triangles per cell."""
    fractional = np.column_stack(((xy[:, 0] - local.c) / local.a, (xy[:, 1] - local.f) / local.e))
    indices = np.floor(fractional).astype(np.int64)
    col, row = indices.T
    if (row.min() < 0 or col.min() < 0 or row.max() >= complete.shape[0] or col.max() >= complete.shape[1]
        or not complete[row, col].all()):
        raise RuntimeError('A terrain point has no complete source cell for interpolation')
    u, v = (fractional - indices).T
    nw, ne, sw, se = grid[row, col], grid[row, col + 1], grid[row + 1, col], grid[row + 1, col + 1]
    return np.where(u + v <= 1, nw + (ne - nw) * u + (sw - nw) * v,
                    se + (sw - se) * (1 - u) + (ne - se) * (1 - v))


def join_audit(target, contact, terrains, heights, complete, local):
    points = np.unique(shapely.get_coordinates(shapely.segmentize(contact, SOURCE_RESOLUTION / 2)), axis=0)
    low, high = candidate_height_ranges(terrains, points)
    gap = high - low
    source_z = native_heights(heights, complete, local, points)
    i = int(gap.argmax())
    conflicts = np.flatnonzero(gap > JOIN_ERROR_M)
    conflict_xy = points[conflicts]
    by_actor = {actor: candidate_triangle_heights(tris, conflict_xy) for actor, tris in terrains.items()}
    incompatible = [{'east_north_m': points[id_].tolist(), 'noaa_native_source_height_m': float(source_z[id_]),
                     'existing_height_range_m': [float(low[id_]), float(high[id_])],
                     'join_error_m': float(gap[id_]),
                     'touching_actor_height_ranges_m': {actor: bounds[k].tolist() for actor, bounds in by_actor.items()
                                                        if np.isfinite(bounds[k]).all()}}
                    for k, id_ in enumerate(conflicts)]
    slopes = []
    lo, hi = np.asarray(target.bounds).reshape(2, 2)
    for fixed_axis in (0, 1):
        fixed = np.arange(np.ceil(lo[fixed_axis] * 2) / 2, hi[fixed_axis], SOURCE_RESOLUTION)
        limits = [lo[1 - fixed_axis] - 1, hi[1 - fixed_axis] + 1]
        start_end = np.empty((len(fixed), 2, 2))
        start_end[:, :, fixed_axis] = fixed[:, None]
        start_end[:, :, 1 - fixed_axis] = limits
        lines = shapely.intersection(shapely.linestrings(start_end), target, grid_size=PRECISION_M)
        segs = [part for part in shapely.get_parts(lines) if part.geom_type == 'LineString' and part.length >= .5]
        endpoints = shapely.get_coordinates(shapely.boundary(segs)).reshape(-1, 2, 2)
        z, _ = candidate_height_ranges(terrains, endpoints.reshape(-1, 2))
        grade = np.abs(np.diff(z.reshape(-1, 2), axis=1)[:, 0]) / shapely.length(segs)
        j = int(grade.argmax())
        slopes.append({'direction': 'north-south' if fixed_axis == 0 else 'east-west',
                       'samples': len(grade), 'steepest_necessary_grade': float(grade[j]),
                       'samples_over_half_grade': int((grade > MAX_GRADE).sum()),
                       'samples_over_45_degrees': int((grade > 1).sum()),
                       'steepest_pair_xy': endpoints[j].tolist(),
                       'steepest_pair_heights_m': z.reshape(-1, 2)[j].tolist()})
    return {'sample_spacing_m': SOURCE_RESOLUTION / 2, 'samples': len(points),
            'maximum_allowed_3d_join_error_m': JOIN_ERROR_M,
            'overconstrained_join_samples': len(conflicts), 'conflicting_joins': incompatible,
            'largest_join_conflict_m': float(gap[i]), 'largest_join_conflict_xy': points[i].tolist(),
            'largest_join_conflict_height_range_m': [float(low[i]), float(high[i])],
            'source_to_join_abs_difference_m': float(np.maximum(np.abs(source_z - low), np.abs(source_z - high)).max()),
            'necessary_cross_section_grades': slopes}


def regrade_bed_tip(full_bed, conflicts):
    """Refine one native CUDEM cell column at the incompatible west tip."""
    pins = np.array([row['east_north_m'] for row in conflicts])
    if len(pins) != 2 or pins[0, 0] != pins[1, 0]:
        raise RuntimeError('The retained-bed contacts do not form one straight tip')
    targets = []
    for row in conflicts:
        actors = row['touching_actor_height_ranges_m']
        land = [limits for actor, limits in actors.items() if actor != BED_ACTOR]
        if BED_ACTOR not in actors or len(land) != 1 or abs(land[0][1] - land[0][0]) > JOIN_ERROR_M:
            raise RuntimeError('An ambiguous land/bed junction requires a broader retained-actor adjustment')
        targets.append(land[0][0])
    pin_height = np.asarray(targets)
    east = pins[0, 0]
    nodes = np.unique(full_bed.reshape(-1, 3), axis=0)
    col = nodes[np.abs(nodes[:, 0] - east) <= PRECISION_M]
    south = col[col[:, 1] < pins[:, 1].min()].max(axis=0, initial=-np.inf)[1]
    north = col[col[:, 1] > pins[:, 1].max()].min(axis=0, initial=np.inf)[1]
    west = nodes[nodes[:, 0] < east, 0].max(initial=-np.inf)
    if not np.isfinite([south, north, west]).all() or east - west > 10 + JOIN_ERROR_M or north - south > 30:
        raise RuntimeError('The protected CUDEM taper cannot be supported by one native cell column')
    patch_window = shapely.box(west, south, east, north)
    p = shapely.polygons(full_bed[:, :, :2])
    chosen = shapely.covered_by(p, patch_window)
    patch = shapely.union_all(p[chosen], grid_size=PRECISION_M)
    if patch.symmetric_difference(patch_window).area > JOIN_ERROR_M:
        raise RuntimeError('The proposed CUDEM taper crosses a missing or disconnected retained cell')
    refined = shapely.snap(p[chosen], shapely.MultiPoint(pins), 2 * PRECISION_M)
    built = shapely.get_parts(shapely.constrained_delaunay_triangles(refined))
    xy = shapely.get_coordinates(shapely.get_exterior_ring(built)).reshape(-1, 4, 2)[:, :3]
    old = candidate_height_ranges({BED_ACTOR: full_bed[chosen]}, xy.reshape(-1, 2))[0].reshape(xy.shape[:2])
    adjusted = old.copy()
    right = (np.abs(xy[:, :, 0] - east) <= PRECISION_M) & (xy[:, :, 1] > south) & (xy[:, :, 1] < north)
    adjusted[right] = np.interp(xy[:, :, 1][right], pins[:, 1], pin_height)
    new_patch = np.dstack((xy, adjusted))
    new_area = shapely.union_all(shapely.polygons(xy), grid_size=PRECISION_M)
    if new_area.symmetric_difference(patch).area > PRECISION_M:
        raise RuntimeError('Remeshing changes the protected CUDEM footprint')
    actual = candidate_height_ranges({BED_ACTOR: new_patch}, pins)
    if abs(actual - pin_height).max() > JOIN_ERROR_M:
        raise RuntimeError('The refined CUDEM tip fails the two exact land contacts')
    max_grade = float(face_grades(new_patch).max())
    if max_grade > MAX_GRADE:
        raise RuntimeError(f'The new local CUDEM patch is too steep ({max_grade:.3f} grade)')
    outside_rim = shapely.difference(patch.boundary, shapely.LineString([(east, south), (east, north)]),
                                     grid_size=PRECISION_M)
    q = shapely.get_coordinates(shapely.segmentize(outside_rim, .25))
    seam = float(np.abs(candidate_height_ranges({BED_ACTOR: full_bed[chosen]}, q)
                        - candidate_height_ranges({BED_ACTOR: new_patch}, q)).max())
    if seam > JOIN_ERROR_M:
        raise RuntimeError('Refining the CUDEM tip moves an outside patch join')
    return new_patch, chosen, {'bounds_east_north_m': patch.bounds, 'old_faces': int(chosen.sum()),
                               'new_faces': len(new_patch), 'max_vertex_change_m': float(np.abs(adjusted - old).max()),
                               'old_peak_grade': float(face_grades(full_bed[chosen]).max()),
                               'new_peak_grade': max_grade, 'outside_seam_sample_shift_m': seam}


def retained_breakpoints(terrains, target):
    triangles = np.concatenate(list(terrains.values()))
    boundaries = shapely.polygons(triangles[:, :, :2])
    nearby = shapely.STRtree(boundaries).query(target.boundary, predicate='intersects')
    intersect = shapely.intersection(boundaries[nearby], target.boundary, grid_size=PRECISION_M)
    return np.unique(shapely.get_coordinates(intersect), axis=0)


def supported_triangles(target, complete, local, join_nodes):
    touched = rasterize([target], out_shape=complete.shape, transform=local, all_touched=True).astype(bool)
    r, c = np.nonzero(touched & complete)
    x, y = np.round(local.c + c * local.a, 6), np.round(local.f + r * local.e, 6)
    nw, ne = np.column_stack((x, y)), np.column_stack((x + local.a, y))
    sw, se = np.column_stack((x, y + local.e)), np.column_stack((x + local.a, y + local.e))
    native = shapely.polygons(np.concatenate((np.stack((nw, sw, ne), axis=1), np.stack((ne, sw, se), axis=1))))
    clipped = shapely.intersection(native, target, grid_size=PRECISION_M)
    geometry = shapely.get_parts(clipped)
    pieces = geometry[shapely.get_type_id(geometry) == shapely.GeometryType.POLYGON]
    # The source cell grid and existing edges both contribute seam vertices
    # so every joined face remains planar right up to the protected boundary.
    left, right = shapely.STRtree(pieces).query(shapely.points(join_nodes), predicate='dwithin',
                                               distance=2 * PRECISION_M)
    order = np.argsort(right, kind='stable')
    by_piece = right[order]
    for indices in np.split(order, np.flatnonzero(np.diff(by_piece)) + 1):
        if len(indices):
            index = right[indices[0]]
            pieces[index] = shapely.snap(pieces[index], shapely.MultiPoint(join_nodes[left[indices]]), 2 * PRECISION_M)
    built = shapely.get_parts(shapely.constrained_delaunay_triangles(pieces))
    xy = shapely.get_coordinates(shapely.get_exterior_ring(built)).reshape(-1, 4, 2)[:, :3]
    footprints = shapely.polygons(xy)
    combined = shapely.union_all(footprints, grid_size=PRECISION_M)
    if combined.symmetric_difference(target).area > 0.00001 or shapely.area(footprints).sum() - combined.area > 0.00001:
        raise RuntimeError('The finite-source tessellation leaves a gap, extends beyond the opening or overlaps itself')
    return xy


def harmonic_correction(xyz, faces, fixed, desired):
    edges = np.unique(np.sort(np.concatenate((faces[:, :2], faces[:, 1:], faces[:, (0, 2)])), axis=1), axis=0)
    ii = edges.ravel()
    jj = edges[:, ::-1].ravel()
    weight = 1 / np.linalg.norm(xyz[ii, :2] - xyz[jj, :2], axis=1)
    diagonal = np.bincount(ii, weights=weight, minlength=len(xyz))

    def apply_laplacian(v):
        return diagonal * v - np.bincount(ii, weights=weight * v[jj], minlength=len(xyz))

    result = desired.copy()
    residual = -apply_laplacian(result)
    residual[fixed] = 0
    scaled = residual / diagonal
    direction = scaled.copy()
    norm = residual @ scaled
    for _ in range(1000):
        if np.abs(scaled).max() < 1e-9:
            break
        influence = apply_laplacian(direction)
        influence[fixed] = 0
        step = norm / (direction @ influence)
        result += step * direction
        residual -= step * influence
        scaled = residual / diagonal
        next_norm = residual @ scaled
        direction = scaled + (next_norm / norm) * direction
        norm = next_norm
    else:
        raise RuntimeError('The protected source-relative transition did not converge')
    if not np.isfinite(result).all() or np.abs(result).max() > np.abs(desired[fixed]).max() + PRECISION_M:
        raise RuntimeError('The source-relative correction did not remain finite and bounded by its pins')
    return result


def solve_grade_closure(target, lower, upper, faces, operators, grade_limits):
    """Minimize positive violations of convex face-grade limits within height boxes."""
    base = np.einsum('fij,fj->fi', operators, target[faces])
    weight = 1 / np.square(np.linalg.svd(operators, compute_uv=False)[:, 0])
    ids = faces.ravel()
    diagonal = np.bincount(ids, weights=(3 * weight[:, None] * np.square(operators).sum(axis=1)).ravel(),
                           minlength=len(target))
    lower, upper = lower - target, upper - target

    def residual_gradient(shift):
        slopes = base + np.einsum('fij,fj->fi', operators, shift[faces])
        grade = np.linalg.norm(slopes, axis=1)
        residual = np.maximum(grade - grade_limits, 0)
        normal = slopes / np.maximum(grade[:, None], 1e-15)
        face_gradient = np.einsum('fij,fi->fj', operators, normal)
        leverage = weight * residual
        gradient = np.bincount(ids, weights=(leverage[:, None] * face_gradient).ravel(), minlength=len(target))
        return residual, leverage, gradient

    shift = np.zeros_like(target)
    momentum = shift.copy()
    checkpoints = []
    for i in range(8001):
        if i % 100 == 0:
            residual, leverage, gradient = residual_gradient(shift)
            peak = float(residual.max())
            gap = np.minimum(gradient * (lower - shift), gradient * (upper - shift)).sum()
            # The nonnegative sum of supporting planes proves a lower
            # bound for any candidate in the allowed height boxes.
            unavoidable = float((leverage @ residual + gap) / leverage.sum()) if leverage.any() else 0.
            checkpoints.append({'iteration': i, 'peak_grade_residual': peak, 'grade_lower_bound': unavoidable})
            if peak < SLOPE_TOLERANCE / 2:
                return target + shift, {'projection_iterations': i, 'checkpoints': checkpoints}
            if unavoidable > SLOPE_TOLERANCE / 2:
                return None, {'status': 'rejected', 'reason': 'The expanded coupled face limits remain incompatible',
                              'projection_iterations': i, 'checkpoints': checkpoints}
        _, _, gradient = residual_gradient(momentum)
        update = np.clip(momentum - gradient / diagonal, lower, upper)
        momentum = update + (i / (i + 3)) * (update - shift)
        shift = update
    return None, {'status': 'rejected', 'reason': 'The expanded grade solve did not reach its feasibility tolerance',
                  'projection_iterations': 8000, 'checkpoints': checkpoints}


def protect_interior_grades(land, faces, restored, fixed, source_grade, forbid_new_steep, closure=False):
    """Repair only the new interior grade crossings without moving any pins."""
    base_grade = face_grades(restored[faces])
    unsafe = forbid_new_steep & (base_grade > STEEP_GRADE)
    if not unsafe.any():
        return restored, {'target_faces': 0, 'projection_iterations': 0}
    trees = shapely.STRtree(shapely.polygons(land[faces[unsafe], :2]))
    within, _ = trees.query(shapely.points(land[:, :2]), predicate='dwithin', distance=JOIN_BAND_M + SOURCE_RESOLUTION)
    editable = np.zeros(len(land), dtype=bool)
    editable[within] = True
    editable &= ~fixed
    initial_editable = int(editable.sum())
    if closure:
        # Include artificial freezes that share a face with the original
        # solve and one transition ring. True terrain/bed pins stay fixed.
        for _ in range(CLOSURE_RINGS):
            editable[faces[editable[faces].any(axis=1)]] = True
            editable &= ~fixed
    affected = editable[faces].any(axis=1)
    affected_faces = faces[affected]
    used, local = np.unique(affected_faces, return_inverse=True)
    local = local.reshape(-1, 3)
    z = restored[used, 2]
    cap = np.abs(restored[:, 2] - land[:, 2]).max()
    # Near an unsafe interior face, the measured source profile itself must
    # remain reachable. Keep the absolute range set by the mandatory joins.
    low = np.maximum(np.minimum(z, land[used, 2]) - INTERIOR_ADJUSTMENT_CAP_M, land[used, 2] - cap)
    high = np.minimum(np.maximum(z, land[used, 2]) + INTERIOR_ADJUSTMENT_CAP_M, land[used, 2] + cap)
    baseline = np.maximum(np.maximum(base_grade[affected], source_grade[affected]), 1.5)
    limit = np.where(forbid_new_steep[affected], STEEP_GRADE - .0002, baseline)
    operators = gradients(land[affected_faces])
    if closure:
        active = editable[used]
        answer, projection = solve_grade_closure(z, np.where(active, low, z), np.where(active, high, z),
                                                local, operators, limit)
        projection.update({'closure_rings': CLOSURE_RINGS, 'initial_editable_vertices': initial_editable,
                           'expanded_editable_vertices': int(editable.sum()), 'incident_faces': len(local),
                           'physical_seam_vertices_kept_fixed': int(fixed.sum()), 'target_faces': int(unsafe.sum())})
        if answer is None:
            return restored, projection
    else:
        answer, iterations = project_heights(high, z, low, editable[used], local, operators, limit)
        projection = {'projection_iterations': iterations, 'target_faces': int(unsafe.sum())}
    combined = restored.copy()
    combined[used, 2] = np.round(answer, 6)
    delta = abs(combined[:, 2] - restored[:, 2])
    if delta[fixed].max(initial=0) > PRECISION_M or np.abs(combined[:, 2] - land[:, 2]).max() > cap + PRECISION_M:
        raise RuntimeError('The bounded grade projection moves a retained join or exceeds the mandatory pin range')
    projection.update({'changed_vertices': int((delta > PRECISION_M).sum()),
                       'max_additional_source_shape_adjustment_m': float(delta.max()),
                       'maximum_native_grade_among_targets': float(source_grade[unsafe].max())})
    return combined, projection


def fit_paired_trial(target, terrains, footprints, heights, complete, local, baseline, closure=False):
    conflicts = baseline['protected_join_audit']['conflicting_joins']
    bed_xyz, bed_faces = coast.read_mesh(COUPLED / 'retained_bed.obj')
    full_bed = bed_xyz[bed_faces]
    patch, replaced, bed_report = regrade_bed_tip(full_bed, conflicts)
    patch_shape = shapely.union_all(shapely.polygons(patch[:, :, :2]), grid_size=PRECISION_M)
    other = shapely.union_all([shape_ for actor, shape_ in footprints.items() if actor != BED_ACTOR],
                              grid_size=PRECISION_M)
    patch_overlap = float(patch_shape.intersection(other).area)
    old_patch = shapely.union_all(shapely.polygons(full_bed[replaced, :, :2]), grid_size=PRECISION_M)
    old_overlap = float(old_patch.intersection(other).area)
    nonbed = np.concatenate([triangles for actor, triangles in terrains.items() if actor != BED_ACTOR])
    old_protrusion, old_coplanar = land_overlap_audit(full_bed[replaced], nonbed)
    new_protrusion, new_coplanar = land_overlap_audit(patch, nonbed)
    bed_report.update({'existing_actor_xy_overlap_before_after_m2': [old_overlap, patch_overlap],
                       'max_protrusion_above_land_before_after_m': [old_protrusion, new_protrusion],
                       'near_coplanar_bed_land_area_before_after_m2': [old_coplanar, new_coplanar]})
    if patch_overlap > old_overlap + PRECISION_M or new_protrusion > JOIN_ERROR_M or new_coplanar > PRECISION_M:
        raise RuntimeError(f'The refined CUDEM band creates a new or unsafely lifted existing overlap: {bed_report}')
    intersects_patch = shapely.covered_by(shapely.polygons(terrains[BED_ACTOR][:, :, :2]), patch_shape)
    stitched = {**terrains, BED_ACTOR: np.concatenate((terrains[BED_ACTOR][~intersects_patch], patch))}
    seam = retained_breakpoints(stitched, target)
    planar_faces = supported_triangles(target, complete, local, seam)
    flat = np.dstack((planar_faces, np.zeros(planar_faces.shape[:2])))
    land, faces = mesh_from_triangles(flat)
    xy = land[:, :2]
    land[:, 2] = native_heights(heights, complete, local, xy)
    fixed = shapely.distance(shapely.points(xy), target.boundary) <= 2 * PRECISION_M
    low, high = candidate_height_ranges(stitched, xy[fixed])
    if np.abs(high - low).max() > JOIN_ERROR_M:
        raise RuntimeError('The paired approach still has incompatible retained heights')
    target_delta = np.zeros(len(land))
    target_delta[fixed] = (low + high) / 2 - land[fixed, 2]
    correction = harmonic_correction(land, faces, fixed, target_delta)
    restored = land.copy()
    restored[:, 2] = np.round(land[:, 2] + correction, 6)
    source_grade = face_grades(land[faces])
    centroids = land[faces, :2].mean(axis=1)
    near_beach = (centroids[:, 1] > -365) & (centroids[:, 0] > 1040)
    join_band = shapely.distance(shapely.points(centroids), target.boundary) <= JOIN_BAND_M
    protect = (source_grade <= STEEP_GRADE) & (~join_band | near_beach)
    try:
        restored, grade_projection = protect_interior_grades(land, faces, restored, fixed, source_grade, protect,
                                                             closure=closure)
    except RuntimeError as failure:
        grade_projection = {'status': 'rejected', 'reason': str(failure)}
    correction = restored[:, 2] - land[:, 2]
    land_mesh = restored[faces]
    samples = np.unique(np.vstack((seam, shapely.get_coordinates(shapely.segmentize(target.boundary, .25)))), axis=0)
    join_lo, join_hi = candidate_height_ranges(stitched, samples)
    final_lo, final_hi = candidate_height_ranges({'restored': land_mesh}, samples)
    seam_shift = float(np.maximum(np.abs(join_lo - final_hi), np.abs(join_hi - final_lo)).max())
    if seam_shift > JOIN_ERROR_M:
        raise RuntimeError(f'The paired fill leaves a retained-edge mismatch of {seam_shift:.6f} m')
    final_grade = face_grades(land_mesh)
    for_along_route = np.column_stack((np.full(81, 1045.), np.linspace(-365., -345., 81)))
    surrounding = {**stitched, 'inland restoration': land_mesh}
    route_low, route_high = candidate_height_ranges(surrounding, for_along_route)
    route = (route_low + route_high) / 2
    route_grade = np.abs(np.diff(route) / np.diff(for_along_route[:, 1]))
    area = shapely.area(shapely.polygons(land_mesh[:, :, :2]))
    added_steep = (final_grade > MAX_GRADE) & (source_grade <= MAX_GRADE)
    added_45 = (final_grade > STEEP_GRADE) & (source_grade <= STEEP_GRADE)
    added_extreme = (final_grade > 1.5) & (source_grade <= 1.5)
    crosses = baseline['protected_join_audit']['necessary_cross_section_grades']
    steepest = max(crosses, key=lambda section: section['steepest_necessary_grade'])
    endpoints = np.asarray(steepest['steepest_pair_xy'])
    native = native_heights(heights, complete, local, endpoints)
    output = {'bed_patch': bed_report,
              'terrain_vertices': len(land), 'terrain_faces': len(faces),
              'terrain_area_m2': float(area.sum()), 'full_perimeter_join_samples': len(samples),
              'max_fill_join_shift_m': seam_shift, 'max_abs_land_source_change_m': float(np.abs(correction).max()),
              'land_source_change_abs_p90_m': float(np.percentile(np.abs(correction), 90)),
              'peak_face_grade_native_adjusted': [float(source_grade.max()), float(final_grade.max())],
              'worst_retained_cross_section': {'endpoints_east_north_m': endpoints.tolist(),
                  'native_source_heights_m': native.tolist(),
                  'native_source_mean_grade': float(abs(native[1] - native[0]) / np.linalg.norm(endpoints[1] - endpoints[0])),
                  'retained_required_mean_grade': steepest['steepest_necessary_grade']},
              'faces_newly_over_half_grade': int(added_steep.sum()),
              'faces_newly_over_half_grade_area_m2': float(area[added_steep].sum()),
              'faces_newly_over_45_degrees': int(added_45.sum()),
              'faces_newly_over_45_degrees_area_m2': float(area[added_45].sum()),
              'faces_newly_over_45_degrees_beyond_2m_join': int((added_45 & ~join_band).sum()),
              'maximum_newly_over_45_degrees_grade': float(final_grade[added_45].max(initial=0)),
              'new_steep_grade_projection': grade_projection,
              'faces_newly_over_150_percent': int(added_extreme.sum()),
              'beach_mouth_peak_face_grade_native_adjusted': [float(source_grade[near_beach].max(initial=0)),
                                                            float(final_grade[near_beach].max(initial=0))],
              'beach_mouth_new_faces_over_45_degrees': int((added_45 & near_beach).sum()),
              'beach_mouth_east_m': 1045., 'beach_mouth_north_bounds_m': [-365., -345.],
              'beach_mouth_route_peak_sampled_grade': float(route_grade.max()),
              'beach_mouth_route_steps_over_half_grade': int((route_grade > MAX_GRADE).sum())}
    reasons = []
    if grade_projection.get('status') == 'rejected':
        reasons.append(grade_projection['reason'])
    if (added_45 & ~join_band).any():
        reasons.append('The fitted terrain introduces slopes above 45 degrees beyond the 2 m join band.')
    if (added_45 & near_beach).any() or route_grade.max() > 1:
        reasons.append('The beach approach gains steep faces or exceeds 45 degrees along the sample route.')
    output['blocking_findings'] = reasons
    bed_mesh = np.concatenate((full_bed[~replaced], patch))
    return (restored, faces), mesh_from_triangles(bed_mesh), output


def analyze(fine_path, paired=False, closure=False):
    heights, complete, local, support, source_report = read_native_source(SEARCH)
    terrains, footprints, records = read_existing(SEARCH, fine_path)
    occupied = shapely.union_all(list(footprints.values()), grid_size=PRECISION_M)
    target, contact, opening = opening_component(occupied, support, SEARCH, SEED)
    contacts = {actor: shapely.intersection(contact, geom.boundary, grid_size=PRECISION_M).length
                for actor, geom in footprints.items()}
    result = {'search_bounds_east_north_m': SEARCH, 'seed_east_north_m': SEED,
              'source': source_report, 'candidate_actors': records, 'opening': opening,
              'contact_by_actor_m': {actor: length for actor, length in contacts.items() if length > PRECISION_M},
              'protected_join_audit': join_audit(target, contact, terrains, heights, complete, local)}
    blockers = []
    if opening['perimeter_m'] - opening['retained_actor_contact_m'] > JOIN_ERROR_M:
        blockers.append('The existing terrain does not bound the complete source-supported opening.')
    if opening['area_outside_finite_source_m2'] > PRECISION_M:
        blockers.append('Part of the target extends beyond complete measured source cells.')
    if result['protected_join_audit']['overconstrained_join_samples']:
        blockers.append('Existing terrain actors require different elevations at coincident protected boundary points.')
    cross_sections = result['protected_join_audit']['necessary_cross_section_grades']
    if any(section['steepest_necessary_grade'] > MAX_GRADE for section in cross_sections):
        blockers.append('Existing protected heights force grades above the shoreline trial limit.')
    result.update({'status': 'rejected' if blockers else 'passed initial feasibility only',
                   'blocking_findings': blockers, 'geometry_generated': False,
                   'artistic_height_changes_made': False,
                   'limitations': ('Cross-section grades are mathematical lower bounds using protected endpoint '
                                   'heights. No collision asset or gameplay test was produced. NOAA vertical '
                                   'datums were not adjusted; the existing CUDEM contacts are provisional.')})
    if not paired:
        return result
    try:
        land, bed, fit = fit_paired_trial(target, terrains, footprints, heights, complete, local, result, closure=closure)
    except RuntimeError as failure:
        result['paired_trial'] = {'status': 'rejected', 'blocking_findings': [str(failure)]}
        return result, None, None
    result['paired_trial'] = fit
    if fit['blocking_findings']:
        fit['status'] = 'rejected'
        return result, None, None
    fit['status'] = 'passed numerical guards'
    result['locked_join_baseline_status'] = result['status']
    result['status'] = fit['status']
    return result, land, bed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fine', choices=('combined', 'continuous'), default='combined')
    parser.add_argument('--write-audit', action='store_true', help='Save a new local report without overwriting.')
    parser.add_argument('--paired', action='store_true', help='Fit a coupled trial and export only if it passes all guards.')
    parser.add_argument('--closure', action='store_true', help='Include the incident neighborhood in a separate paired trial.')
    args = parser.parse_args()
    if args.closure and not args.paired:
        parser.error('--closure requires --paired')
    fine_path = COMBINED_LIPS if args.fine == 'combined' else COUPLED / 'coast_1m_inset.obj'
    output = OUTPUT if args.fine == 'combined' else OUTPUT.with_name(OUTPUT.name + '_continuous')
    if args.paired:
        output = output.with_name(output.name + '_paired')
    if args.closure:
        output = output.with_name(output.name + '_closure')
    if args.write_audit and output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    if args.paired:
        report, land, bed = analyze(fine_path, paired=True, closure=args.closure)
        if args.write_audit and land is not None:
            report['geometry_generated'] = True
            report['artistic_height_changes_made'] = True
    else:
        report = analyze(fine_path)
    if args.write_audit:
        output.mkdir()
        if args.paired and land is not None:
            for name, (vertices, faces) in (('restored_inland_terrain.obj', land), ('retained_bed.obj', bed)):
                with (output / name).open('x', encoding='ascii', newline='\n') as stream:
                    stream.write('# E1045 source-supported paired terrain trial. Local easting/northing/Z in meters.\n')
                    np.savetxt(stream, vertices, fmt='v %.6f %.6f %.6f')
                    np.savetxt(stream, faces + 1, fmt='f %d %d %d')
        with (output / 'audit.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
