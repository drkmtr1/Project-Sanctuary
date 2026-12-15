"""Trace why the source-supported shoreline scan excludes the open E760 strip.

This diagnostic compares finite CUDEM samples with the visible v46 mesh
footprints. The elevated cutoffs measure sensitivity only. They do not define
land, water, or an elevation datum conversion.
"""

import json

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

from build_lanikai_route_bed_replacement import (
    COAST_GAP_BOUNDS,
    PRECISION_M,
    V46_SURFACES,
    coast,
    support_footprint,
)


SCAN_LO = np.array([500, -700])
SCAN_HI = np.array([1150, 30])
PROBE = shapely.Point(760, -148)
HEIGHT_TESTS_M = (coast.MAX_SOURCE_HEIGHT_M, 1.75, 2.5, 3.0, 4.0, None)
REPORT = coast.ROOT / 'reports/local/shore-open-e760-support.json'
WATER_GUIDE = coast.ROOT / 'data/raw/noaa_ccap_2021/water/kailua_water_window.tif'


def source_nodes():
    """Take the diagnostic subset of the same warped raster as --coast-gaps."""
    coast_lo, coast_hi = map(np.asarray, COAST_GAP_BOUNDS)
    halo = coast.SAMPLE_HALO_M
    raster = coast.offshore_heights(coast.ORIGIN, coast_lo - halo, coast_hi + halo)
    x0, y0 = SCAN_LO - coast_lo + halo
    x1, y1 = SCAN_HI - coast_lo + halo
    return raster[y0:y1 + 1, x0:x1 + 1]


def terrain_coverage(scan):
    coast.LO, coast.HI = SCAN_LO, SCAN_HI
    land_sources = [coast.DERIVED / path for path in V46_SURFACES.values()
                    if coast.DERIVED / path != coast.BED]
    ground = coast.local_faces(land_sources, 10)
    land = shapely.union_all(shapely.polygons(ground[:, :, :2]), grid_size=PRECISION_M)
    vertices, faces = coast.read_mesh(coast.BED)
    bed_faces = shapely.polygons(vertices[faces, :2])
    nearby = shapely.intersects(bed_faces, scan.buffer(12))
    seabed = shapely.union_all(bed_faces[nearby], grid_size=PRECISION_M)
    return land, seabed


def component_at_probe(components):
    matches = [part for part in coast.polygonal(components) if part.covers(PROBE)]
    if len(matches) != 1:
        raise RuntimeError(f'Expected exactly one uncovered component at {PROBE}')
    return matches[0]


def water_guide_counts(points):
    longitude, latitude = json.loads((coast.ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
    projected_origin = np.asarray(Transformer.from_crs(4326, 6634, always_xy=True)
                                  .transform(longitude, latitude))
    with rasterio.open(WATER_GUIDE) as guide:
        transform = Transformer.from_crs(6634, guide.crs, always_xy=True)
        east, north = transform.transform(*(points + projected_origin).T)
        bounds = guide.bounds
        in_guide = ((bounds.left <= east) & (east < bounds.right)
                    & (bounds.bottom < north) & (north <= bounds.top))
        sampled = guide.sample(zip(east[in_guide], north[in_guide]), masked=True)
        values = np.ma.array([int(value[0]) if not np.ma.is_masked(value[0]) else -1
                              for value in sampled])
    return {
        'cell_centers_in_guide_bounds': int(in_guide.sum()),
        'cell_centers_with_valid_guide': int((values >= 0).sum()),
        'cell_centers_classified_open_water': int((values == 1).sum()),
    }


def main():
    if REPORT.exists():
        raise FileExistsError(f'Refusing to overwrite {REPORT}')
    lower, upper = coast.ORIGIN + SCAN_LO, coast.ORIGIN + SCAN_HI
    scan = shapely.box(*lower, *upper)
    raster = source_nodes()
    finite = np.isfinite(raster)
    land, seabed = terrain_coverage(scan)
    occupied = shapely.union(land, seabed, grid_size=PRECISION_M)
    east, north = np.meshgrid(np.arange(raster.shape[1] - 1), np.arange(raster.shape[0] - 1))
    centers = lower + 0.5 + np.column_stack((east.ravel(), north.ravel()))
    points = shapely.points(centers)
    baseline_centers = None
    rows = []
    for ceiling in HEIGHT_TESTS_M:
        valid = finite if ceiling is None else finite & (raster <= ceiling)
        usable = valid[:-1, :-1] & valid[:-1, 1:] & valid[1:, :-1] & valid[1:, 1:]
        y, x = np.where(usable)
        support = support_footprint(lower + np.column_stack((x, y)), lower, upper)
        gap = component_at_probe(shapely.difference(support, occupied, grid_size=PRECISION_M))
        in_gap = shapely.covers(gap, points)
        relevant = in_gap if baseline_centers is None else in_gap & ~baseline_centers
        rows.append({
            'max_source_node_height_m': ceiling,
            'gap_area_m2': gap.area,
            'gap_bounds_east_north_m': gap.bounds,
            'source_eligibility_rim_m': gap.boundary.intersection(support.boundary).length,
            'scan_window_rim_m': gap.boundary.intersection(scan.boundary).length,
            'land_contact_m': gap.boundary.intersection(land.boundary).length,
            'seabed_contact_m': gap.boundary.intersection(seabed.boundary).length,
            'cell_centers_in_gap': int(in_gap.sum()),
            'guide_count_scope': 'baseline component' if baseline_centers is None else 'centers added to the baseline component',
            'guide_cell_centers_in_scope': int(relevant.sum()),
            **water_guide_counts(centers[relevant]),
        })
        if baseline_centers is None:
            baseline_centers = in_gap

    result = {
        'bounds_east_north_m': [*lower, *upper],
        'component_probe_east_north_m': [PROBE.x, PROBE.y],
        'source_node_spacing_m': 1,
        'source_node_count': int(raster.size),
        'nonfinite_source_node_count': int((~finite).sum()),
        'cudem_source': coast.CUDEM.relative_to(coast.ROOT).as_posix(),
        'water_guide': WATER_GUIDE.relative_to(coast.ROOT).as_posix(),
        'threshold_trials': rows,
        'limitations': ('These are exact mesh footprints clipped by four-node raster eligibility. '
                        'NOAA CUDEM and NOAA land have unaligned vertical datums. The 2021 '
                        'C-CAP comparison is deterministic, partial, and uses cell centers. '
                        'It does not define a surveyed shoreline or authorize terrain edits.'),
    }
    with REPORT.open('x', encoding='utf-8') as report:
        json.dump(result, report, indent=2)
        report.write('\n')
    print(REPORT)


if __name__ == '__main__':
    main()
