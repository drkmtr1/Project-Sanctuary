"""Compare the E462 attribution rays against installed planar meshes and native half-meter NOAA heights."""

import argparse
from pathlib import Path
import json
from collections import Counter

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

import audit_m01_beach_traverse as route
import build_e1045_inland_coverage_trial as terrain


# Camera pixels within the two pale streaks and the adjacent watery edge.
CORE_U = (.35, .59)
CORE_V = (.343, .372)
IMAGE_ROI_XYXY = (362, 187, 574, 205)
OVERLAP_WINDOW = (492., -148., 520., -116.)
WATER_CLASS_GUIDE = route.ROOT / 'data/raw/noaa_ccap_2021/water/kailua_water_window.tif'
SOURCES = {**route.RECEIVERS,
           'SM_E462_JoinedConnector': route.DERIVED / terrain.V46_SURFACES['SM_Coast_Connector_Provisional']}


def rgb_image(path):
    with rasterio.open(path) as image:
        return image.read([1, 2, 3]).transpose(1, 2, 0).astype(np.int16)


def is_warm_sand(pixels):
    red, green, blue = np.moveaxis(pixels, -1, 0)
    return (red > 100) & (red >= green-2) & (red-blue >= 10)


def read_meshes(surfaces):
    chosen = {
        'SM_Coast_1m_Provisional', 'SM_Coast_Connector_Provisional', 'SM_E462_JoinedFloor',
        'SM_Beach_5m_Cutout', 'SM_E462_RouteShelf', 'Combined shoreline replacement',
        'SM_E462_FarVisible', 'SM_E462_FarCollision',
    }
    meshes, provenance = {}, {}
    low, high = np.array([484., -161.]), np.array([570., -97.])
    for actor in surfaces:
        if actor['label'] not in chosen:
            continue
        key = actor['asset'].split('.')[-1]
        path = SOURCES[key]
        xy_z, faces = terrain.coast.read_mesh(path)
        vertices = xy_z[faces]
        local = ((vertices[:, :, :2].min(axis=1) <= high) & (vertices[:, :, :2].max(axis=1) >= low)).all(axis=1)
        if local.any():
            meshes[actor['label']] = vertices[local]
            provenance[actor['label']] = dict(asset=actor['asset'], **terrain.source_record(path))
    return meshes, provenance


def native_and_guide(points):
    bounds = np.r_[points.min(axis=0)-2, points.max(axis=0)+2]
    grid, complete, local, _, source = terrain.read_native_source(bounds)
    col, row = np.floor((points - [local.c, local.f])/[local.a, local.e]).astype(int).T
    check = (row >= 0) & (col >= 0) & (row < complete.shape[0]) & (col < complete.shape[1])
    valid = check.copy()
    valid[check] = complete[row[check], col[check]]
    result = np.full(len(points), np.nan)
    if valid.any():
        result[valid] = terrain.native_heights(grid, complete, local, points[valid])
    project = json.loads((route.ROOT / 'config/aoi.json').read_text(encoding='utf-8'))
    e0, n0 = Transformer.from_crs(4326, 6634, always_xy=True).transform(*project['origin_lon_lat'])
    with rasterio.open(WATER_CLASS_GUIDE) as water:
        x,y = Transformer.from_crs(6634, water.crs, always_xy=True).transform(points[:, 0]+e0, points[:, 1]+n0)
        labels = [int(label[0]) if not label.mask.any() else None for label in water.sample(zip(x,y), masked=True)]
    return result, labels, source


def overlaps(meshes):
    floor = 'SM_E462_JoinedFloor'
    window = shapely.box(*OVERLAP_WINDOW)
    outlines = {label: shapely.union_all(shapely.polygons(triangles[:, :, :2])).intersection(window)
                for label, triangles in meshes.items()}
    return {label: float(outlines[floor].intersection(shape).area)
            for label,shape in outlines.items() if label != floor}


def report(root):
    traces = json.loads((root / 'traces.json').read_text(encoding='utf-8'))
    baseline = rgb_image(root / 'baseline.png')
    files = list(sorted(root.glob('without-*.png'))) + [root / 'restored.png']
    comparative = {item.stem: rgb_image(item) for item in files}
    x0, y0, x1, y1 = IMAGE_ROI_XYXY
    warm = is_warm_sand(baseline[y0:y1,x0:x1])
    image_controls = {}
    for key, image in comparative.items():
        region = image[y0:y1,x0:x1]
        image_controls[key] = {
            'warm_pixels_in_crop': int(is_warm_sand(region).sum()),
            'baseline_warm_pixels_lost': int((warm & ~is_warm_sand(region)).sum()),
            'baseline_warm_pixels_retained': int((warm & is_warm_sand(region)).sum()),
        }

    # Geometric hits are unrefracted. A rendered color by itself cannot identify bathymetry.
    samples = [row for row in traces['samples'] if row['hits'] and CORE_U[0] <= row['uv'][0] <= CORE_U[1]
               and CORE_V[0] <= row['uv'][1] <= CORE_V[1]]
    positions = np.asarray([row['hits'][0]['hit'] for row in samples])
    if not len(positions):
        raise RuntimeError('Expected confirmed terrain hits in the strip crop')
    meshes, provenance = read_meshes(traces['surfaces'])
    points = positions[:, :2]
    native, guide, source = native_and_guide(points)
    coincident = {actor: terrain.candidate_triangle_heights(tris, points) for actor,tris in meshes.items()}
    pixel_width,pixel_height = baseline.shape[1],baseline.shape[0]
    groups = Counter()
    checked = []
    for index, row in enumerate(samples):
        hit = row['hits'][0]
        hit_z = positions[index,2]
        label = hit['label']
        c_assigned = coincident.get(label)
        assembled_z = finite_or_none(c_assigned[index,1]) if c_assigned is not None else None
        if assembled_z is not None and abs(assembled_z-hit_z) > .008:
            raise RuntimeError(f'Runtime terrain does not match exported source {hit} vs Z={assembled_z}')
        native_z = finite_or_none(native[index])
        ix, iy = round(row['uv'][0]*pixel_width), round(row['uv'][1]*pixel_height)
        warm_pixel = bool(is_warm_sand(baseline[iy,ix]))
        checked.append(dict(uv=row['uv'], pixel_xy=[ix,iy], pixel_rgb=baseline[iy,ix].tolist(),
                            warm_pixel=warm_pixel, top_runtime=hit,
                            native_navd88_height_m=native_z, ccap_water_guide=guide[index],
                            vertical_geometry={name: [finite_or_none(val) for val in values[index]]
                                               for name,values in coincident.items() if np.isfinite(values[index,1])}))
        groups[(label, warm_pixel, bool(hit_z >= .825), native_z is not None)] += 1
    result = {
        'image_roi_xyxy': IMAGE_ROI_XYXY, 'baseline_warm_pixels': int(warm.sum()), 'image_controls': image_controls,
        'fixed_view_trace_samples': checked, 'approximate_water_elevation_m': .825,
        'summary_by_actor_warm_above_water_source_support': [
            {'actor': label, 'warm_pixel': warm, 'runtime_at_or_above_approx_water': above,
             'complete_noaa_cell': supported, 'point_count': count}
            for (label,warm,above,supported),count in groups.items()],
        'paired_mesh_overlap_window_east_north_m': OVERLAP_WINDOW,
        'joined_floor_xy_overlap_m2_by_other_mesh': overlaps(meshes),
        'installed_mesh_inputs': provenance, 'native_source': source,
        'dated_water_guide': terrain.source_record(WATER_CLASS_GUIDE),
        'limitations': 'Projection from the screen under moving water is unrefracted. The 0.825 m artistic water placement '
                       'and NAVD88 terrain provide a project comparison, not a real tidal datum or surveyed land classification. '
                       'C-CAP is a separate dated class guide. XY overlap does not by itself indicate a visible conflict.',
    }
    destination = root / 'source-audit.json'
    encoded = json.dumps(result, indent=2) + '\n'
    with destination.open('x', encoding='utf-8') as stream:
        stream.write(encoded)
    return destination


def finite_or_none(value):
    return float(value) if np.isfinite(value) else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('diagnostic_report', type=Path)
    args = parser.parse_args()
    print(report(args.diagnostic_report.resolve(strict=True)))


if __name__ == '__main__':
    main()
