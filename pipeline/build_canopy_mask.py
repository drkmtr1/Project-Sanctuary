"""Reproject the bounded NOAA canopy window into the local Unreal world frame.

Red encodes mapped canopy or shrub, green marks the bounded data window. A
zero-valued border permits clamped texture sampling to fall back outside it.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'data/raw/noaa_ccap_2021/kailua_canopy_window.tif'
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e, n = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
transform = from_origin(e - 1000, n + 1000, 1, 1)
values = np.full((2000, 2000), 255, dtype=np.uint8)
with rasterio.open(source) as src:
    reproject(rasterio.band(src, 1), values, src_transform=src.transform,
              src_crs=src.crs, dst_transform=transform, dst_crs='EPSG:6634',
              dst_nodata=255, resampling=Resampling.nearest)
coverage = values != 255
canopy = (values == 1) | (values == 2)
rgb = np.zeros((3, 2000, 2000), dtype=np.uint8)
rgb[0] = canopy * 255
rgb[1] = coverage * 255
rgb[:, [0, -1], :] = 0
rgb[:, :, [0, -1]] = 0
out = ROOT / 'data/derived/noaa_ccap_2021'
out.mkdir(parents=True, exist_ok=True)
with rasterio.open(out / 'canopy_mask.png', 'w', driver='PNG', width=2000, height=2000,
                   count=3, dtype='uint8') as dst:
    dst.write(rgb)
report = {'extent_local_m': [-1000, -1000, 1000, 1000],
          'axes': 'image columns east, rows south; world is X east, Y south',
          'covered_pixels': int(coverage.sum()), 'mapped_canopy_pixels': int(canopy.sum()),
          'limitations': '2021 classes 1 and 2 combined for a material mask; no species, height or present-day survey; edge fades to height approximation.'}
(out / 'canopy-mask.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
