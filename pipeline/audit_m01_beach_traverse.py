"""Find a one-way dry traverse on the saved E1045 disposable terrain."""

import argparse
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import shapely
from shapely.affinity import translate
from shapely.geometry import shape

import build_e1045_inland_coverage_trial as terrain


ROOT = terrain.ROOT
DERIVED = terrain.coast.DERIVED
COAST = ROOT / 'data/raw/hawaii_coastline/aoi-query.geojson'
INVENTORY = ROOT / 'reports/local/m01-beach-traverse-runtime-sources.json'
PROFILE = ROOT / 'reports/local/candidate-wading-physics.json'
OUTPUT = ROOT / 'reports/local/m01-beach-traverse-audit.json'
MAP = ROOT / '.local/FallRecoveryTrialV2/Content/GeneratedLocal/Maps/L_BeachPreview.umap'
APPROXIMATE_WATER_M = .825
DRY_FREEBOARD_M = .20
MAXIMUM_ELEVATION_M = 6.50
MAXIMUM_GRADE = .48
CENTERLINE_CLEARANCE_M = 1.10
PREFERRED_INLAND_OFFSET_M = 32.
MINIMUM_PLANNED_LENGTH_M = 830.


# Explicit asset-to-source mapping for the saved disposable Level inventory.
RECEIVERS = {
    'SM_SharedShoreBlendTrial': DERIVED / 'noaa_shared_shore_blend_trial/shore_1m.obj',
    'SM_SharedFillBlendTrial': DERIVED / 'noaa_shared_shore_blend_trial/shore_gap_waterguided_trial.obj',
    'Trial_ContinuousCoarse': terrain.COUPLED / 'coast_5m_cutout.obj',
    'Trial_ContinuousFloor': terrain.COUPLED / 'continuous_bed.obj',
    'Trial_CoastLipsCombined': terrain.COMBINED_LIPS,
    'Trial_LanikaiBedReplacementCoast': DERIVED / 'noaa_lanikai_route_bed_replacement_trial_coast_gaps/lanikai_route_replacement.obj',
    'Trial_E1045PairedLand': terrain.OUTPUT.with_name(terrain.OUTPUT.name + '_paired_closure') / 'restored_inland_terrain.obj',
    'SM_AOI_10m_LanikaiCutout': DERIVED / terrain.V46_SURFACES['NOAA background 10m - provisional missing cells'],
    'SM_Shore_West_Seam_Provisional': DERIVED / terrain.V46_SURFACES['SM_Shore_West_Seam_Provisional'],
    'SM_Shore_South_Seam_Provisional': DERIVED / terrain.V46_SURFACES['SM_Shore_South_Seam_Provisional'],
    'SM_Shore_East_Seam_Provisional': DERIVED / terrain.V46_SURFACES['SM_Shore_East_Seam_Provisional'],
    'SM_E462_JoinedFloor': DERIVED / terrain.V46_SURFACES['SM_E462_JoinedFloor'],
    'SM_E462_RouteShelf': DERIVED / terrain.V46_SURFACES['SM_E462_RouteShelf'],
    'SM_SharedToeBlendTrial': DERIVED / 'noaa_shared_shore_blend_coast_trial/shore_gap_waterguided_trial.obj',
    'SM_E462_FarCollision': DERIVED / 'noaa_10335_e462_far_toe_matched_experiment/e462_far_toe_collision.obj',
    'SM_Shore_Gap_CUDEM_Provisional': DERIVED / 'noaa_cudem_9428/shore_gap_fallback.obj',
    'SM_Lanikai_1m_Provisional': DERIVED / terrain.V46_SURFACES['SM_Lanikai_1m_Provisional'],
    'SM_Lanikai_Stitch_Provisional': DERIVED / terrain.V46_SURFACES['SM_Lanikai_Stitch_Provisional'],
    'SM_Lanikai_Corner_Provisional': DERIVED / terrain.V46_SURFACES['SM_Lanikai_Corner_Provisional'],
}


def search_grid():
    dataset = json.loads(COAST.read_text(encoding='utf-8'))
    oahu = [feature for feature in dataset['features']
            if feature['properties'].get('isle') == 'Oahu' and feature['properties'].get('water') == 0]
    if len(oahu) != 1:
        raise RuntimeError('Expected one historical Oahu land polygon')
    projection = Transformer.from_crs(4326, 6634, always_xy=True)
    origin = projection.transform(*json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat'])
    land = translate(shapely.transform(shape(oahu[0]['geometry']), projection.transform, interleaved=False),
                     xoff=-origin[0], yoff=-origin[1])
    spawn = shapely.Point(190., 0.)
    coast = min(shapely.get_parts(land.boundary), key=lambda segment: segment.distance(spawn))
    along = np.arange(720., -350., -5.)
    stations = coast.project(spawn) + along
    shore = shapely.get_coordinates(shapely.line_interpolate_point(coast, stations))
    forward = shapely.get_coordinates(shapely.line_interpolate_point(coast, stations + 15.))
    behind = shapely.get_coordinates(shapely.line_interpolate_point(coast, stations - 15.))
    normal = (forward - behind)[:, [1, 0]] * [-1., 1.]
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    normal[~shapely.covers(land, shapely.points(shore + normal * 5.))] *= -1
    offsets = np.arange(9., 74., 2.)
    grid = shore[:, None, :] + normal[:, None, :] * offsets[None, :, None]
    return along, offsets, grid


def active_receivers(window, inventory):
    source_meshes, records, blocks = {}, [], []
    if inventory['world'] != '/Game/GeneratedLocal/Maps/L_BeachPreview.L_BeachPreview':
        raise RuntimeError('The inventory must come from the isolated saved daytime candidate')
    bounds = np.asarray(window.bounds).reshape(2, 2)
    for actor in inventory['actors']:
        if (not actor['collision_enabled'] or 'NO_COLLISION' in actor['mode']
                or 'ECR_BLOCK' not in actor['pawn']):
            continue
        box = shapely.box(*actor['bounds_east_north_m'])
        if not box.intersects(window):
            continue
        asset = actor['mesh'].split('.')[-1]
        if asset not in RECEIVERS:
            blocks.append((actor['label'], box))
            continue
        if (not np.allclose(actor['location_cm'], 0.) or not np.allclose(actor['rotation_deg'], 0.)
                or not np.allclose(actor['scale'], 1.)):
            raise RuntimeError(f'Terrain shifted from its audited OBJ transform: {actor["label"]}')
        path = RECEIVERS[asset]
        points, faces = terrain.coast.read_mesh(path)
        positions = points[faces, :2]
        mask = ((positions.min(axis=1) <= bounds[1]) & (positions.max(axis=1) >= bounds[0])).all(axis=1)
        source_meshes[actor['label']] = points[faces[mask]]
        records.append({**terrain.source_record(path), 'actor': actor['label'], 'asset': actor['mesh'],
                        'collider': actor['body_collision'], 'local_faces': int(mask.sum())})
    if 'SM_Shore_1m_Provisional' not in source_meshes or 'SM_Beach_5m_Cutout' not in source_meshes:
        raise RuntimeError('Expected source-backed shoreline and coarse beach collision')
    return source_meshes, records, blocks


def dry_region(meshes, support, obstacles, min_z):
    eligible, excluded = [], []
    for faces in meshes.values():
        if not len(faces):
            continue
        ok = ((terrain.face_grades(faces) <= MAXIMUM_GRADE) & (faces[:, :, 2].min(axis=1) >= min_z)
              & (faces[:, :, 2].max(axis=1) <= MAXIMUM_ELEVATION_M))
        polygons = shapely.polygons(faces[:, :, :2])
        eligible.append(shapely.union_all(polygons[ok], grid_size=terrain.PRECISION_M))
        # Exclude ineligible terrain in overlaps as well. This is conservative for buried faces.
        excluded.append(shapely.union_all(polygons[~ok], grid_size=terrain.PRECISION_M))
    allowed = shapely.intersection(shapely.union_all(eligible, grid_size=terrain.PRECISION_M), support)
    blocked = shapely.union_all([*excluded, *(box for _, box in obstacles)], grid_size=terrain.PRECISION_M)
    return shapely.difference(allowed, blocked, grid_size=terrain.PRECISION_M)


def pick_route(grid, offsets, region):
    path_region = region.buffer(-CENTERLINE_CLEARANCE_M)
    shapely.prepare(path_region)
    allowed = shapely.covers(path_region, shapely.points(grid))
    previous = np.where(allowed[0], 0., np.inf)
    pred = np.full(allowed.shape, -1, dtype=int)
    for station in range(1, len(grid)):
        ii, jj = np.meshgrid(np.flatnonzero(np.isfinite(previous)), np.flatnonzero(allowed[station]), indexing='ij')
        ii, jj = ii.ravel(), jj.ravel()
        near = np.abs(offsets[ii] - offsets[jj]) <= 8.
        ii, jj = ii[near], jj[near]
        steps = np.stack([grid[station - 1, ii], grid[station, jj]], axis=1)
        inside = shapely.covers(path_region, shapely.linestrings(steps))
        valid = np.flatnonzero(inside)
        costs = (previous[ii] + np.linalg.norm(steps[:, 0] - steps[:, 1], axis=1)
                 + .025 * np.square(offsets[ii] - offsets[jj]) + .002 * np.square(offsets[jj] - PREFERRED_INLAND_OFFSET_M))
        next_cost = np.full(len(offsets), np.inf)
        for edge in valid:
            end = jj[edge]
            if costs[edge] < next_cost[end]:
                next_cost[end] = costs[edge]
                pred[station, end] = ii[edge]
        if not np.isfinite(next_cost).any():
            raise RuntimeError(f'Dry corridor breaks at search station {station}, near {grid[station, 0].tolist()}')
        previous = next_cost
    slot = int(np.argmin(previous))
    waypoints = [grid[-1, slot]]
    for station in range(len(grid) - 1, 0, -1):
        slot = pred[station, slot]
        waypoints.append(grid[station - 1, slot])
    original = shapely.LineString(waypoints[::-1])
    simple = shapely.simplify(original, .30)
    path = simple if path_region.covers(simple) else original
    corridor = path.buffer(CENTERLINE_CLEARANCE_M)
    if (not path.is_simple or path.length < MINIMUM_PLANNED_LENGTH_M
            or corridor.difference(region.buffer(.0001)).area > .0001):
        raise RuntimeError('The selected one-way route fails length, self-crossing or full-width coverage')
    return path, corridor


def analyze(inventory_path):
    profile = json.loads(PROFILE.read_text(encoding='utf-8'))
    capsule_radius = profile['capsule_radius_cm'] / 100.
    wave = sum(abs(value) for value in profile['wave_amplitudes_cm']) / 100.
    min_z = APPROXIMATE_WATER_M + wave + DRY_FREEBOARD_M
    stations, offsets, grid = search_grid()
    flat = grid.reshape(-1, 2)
    window = shapely.box(*(flat.min(axis=0) - 10.), *(flat.max(axis=0) + 10.))
    inventory = json.loads(inventory_path.read_text(encoding='utf-8'))
    meshes, records, obstacles = active_receivers(window, inventory)
    _, _, _, support, source = terrain.read_native_source(window.bounds)
    route, swept = pick_route(grid, offsets, dry_region(meshes, support, obstacles, min_z))
    points = shapely.get_coordinates(shapely.segmentize(route, .25))
    heights = np.array([terrain.candidate_triangle_heights(mesh, points)[:, 1] for mesh in meshes.values() if len(mesh)])
    height = np.nanmax(heights, axis=0)
    if not np.isfinite(height).all() or height.min() < min_z or height.max() > MAXIMUM_ELEVATION_M:
        raise RuntimeError('Route centerline disagrees with filtered dry collision height')
    if not support.buffer(.0001).covers(swept):
        raise RuntimeError('The full steering and capsule margin leaves complete NOAA source cells')
    waypoint_xy = shapely.get_coordinates(route)
    return {'status': 'passed numerical route audit', 'map': terrain.source_record(MAP),
            'actor_inventory': terrain.source_record(inventory_path), 'pawn_ocean_profile': terrain.source_record(PROFILE),
            'guide': terrain.source_record(COAST), 'guide_station_limits_m': [float(stations[0]), float(stations[-1])],
            'source': source, 'terrain_meshes': records, 'conservative_collision_obstacles': [name for name, _ in obstacles],
            'horizontal_route_length_m': route.length, 'centerline_clearance_m': CENTERLINE_CLEARANCE_M,
            'capsule_radius_m': capsule_radius, 'tested_ground_grade_limit': MAXIMUM_GRADE,
            'maximum_wave_envelope_m': wave, 'approximate_water_z_m': APPROXIMATE_WATER_M,
            'required_dry_ground_elevation_m': min_z, 'centerline_ground_elevation_range_m': [float(height.min()), float(height.max())],
            'start_ground_elevation_m': float(height[0]), 'height_samples': len(points),
            'waypoints_east_north_m': waypoint_xy.tolist(),
            'limitations': 'The historical shoreline constrains search location only. NOAA coverage uses complete cells. '
                           'Dry height uses the project water plane and a measured wave-amplitude bound. This is a one-way '
                           'numerical route in the isolated saved candidate and does not verify runtime movement or ground contact.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write a new local route audit and waypoints')
    parser.add_argument('--inventory', type=Path, default=INVENTORY, help='Live inventory from check_m01_beach_traverse.py --inventory-only')
    args = parser.parse_args()
    if args.write and OUTPUT.exists():
        raise FileExistsError(f'Refusing overwrite of {OUTPUT}')
    inventory_path = (ROOT / args.inventory).resolve()
    if OUTPUT.parent not in inventory_path.parents:
        raise RuntimeError('Use a local inventory in reports/local')
    report = analyze(inventory_path)
    if args.write:
        with OUTPUT.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ('source', 'terrain_meshes', 'waypoints_east_north_m')}, indent=2))


if __name__ == '__main__':
    main()
