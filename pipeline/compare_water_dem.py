"""Compare dated NOAA water classes against valid source DEM samples.

This is a diagnostic, not shoreline validation: the datasets have different
dates, classification errors, tides, vertical datums and ground coverage.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import reproject

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'data/raw/noaa_10335/subset-manifest.json').read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e, n = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
bounds = (round(e - 100), round(n - 250), round(e + 400), round(n + 250))
datasets = [rasterio.open(ROOT / item['path']) for item in manifest['tiles']]
try:
    merged, transform = merge(datasets, bounds=bounds, res=1, nodata=-9999,
                              masked=True, resampling=Resampling.nearest)
finally:
    for dataset in datasets:
        dataset.close()
dem = merged[0]
valid = ~np.ma.getmaskarray(dem) & np.isfinite(dem.data)
classes = np.full(dem.shape, 255, dtype=np.uint8)
with rasterio.open(ROOT / 'data/raw/noaa_ccap_2021/water/kailua_water_window.tif') as water:
    reproject(rasterio.band(water, 1), classes, src_transform=water.transform,
              src_crs=water.crs, dst_transform=transform, dst_crs='EPSG:6634',
              dst_nodata=255, resampling=Resampling.nearest)
covered = classes != 255
above = dem.data > 0
report = {'bounds_epsg6634_m': bounds, 'resolution_m': 1,
          'valid_dem_and_water_samples': int((valid & covered).sum()),
          'water_class_above_dem_zero': int((valid & covered & (classes == 1) & above).sum()),
          'water_class_at_or_below_dem_zero': int((valid & covered & (classes == 1) & ~above).sum()),
          'nonwater_class_above_dem_zero': int((valid & covered & (classes == 0) & above).sum()),
          'nonwater_class_at_or_below_dem_zero': int((valid & covered & (classes == 0) & ~above).sum()),
          'water_class_with_dem_nodata': int((~valid & covered & (classes == 1)).sum()),
          'nonwater_class_with_dem_nodata': int((~valid & covered & (classes == 0)).sum()),
          'limitations': 'Point-cell comparison only; DEM no-data is not assumed to be water. Source dates, classification errors, tides and mixed vertical datums differ. No accuracy or shoreline position is inferred; CUDEM fallback and mesh rasterization are not modeled.'}
water_heights = dem.data[valid & covered & (classes == 1)]
if water_heights.size:
    report['water_class_dem_quantiles_m'] = {
        str(q): round(float(np.quantile(water_heights, q)), 3) for q in (0, .05, .5, .95, 1)
    }
report['hypothetical_plane_counts'] = {}
for level in (0, .5, .75, 1):
    below_plane = dem.data <= level
    report['hypothetical_plane_counts'][str(level)] = {
        'water_class_below_plane': int((valid & covered & (classes == 1) & below_plane).sum()),
        'nonwater_class_below_plane': int((valid & covered & (classes == 0) & below_plane).sum()),
    }
out = ROOT / 'reports/local/water-dem-comparison.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
