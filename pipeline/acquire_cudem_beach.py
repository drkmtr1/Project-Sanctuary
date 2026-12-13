"""Acquire a bounded NOAA CUDEM beach window for coverage diagnostics.

CUDEM is local mean sea level; it must not silently replace NAVD88 heights.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import rasterio
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[1]
URL = ('https://noaa-nos-coastal-lidar-pds.s3.us-east-1.amazonaws.com/dem/'
       'NCEI_ninth_Topobathy_Hawaii_9428/tiles/ncei19_n21x50_w157x75_2021v1.tif')
BOUNDS = (-157.737, 21.393, -157.717, 21.405)
out = ROOT / 'data/raw/noaa_cudem_9428'
out.mkdir(parents=True, exist_ok=True)
path = out / 'kailua_beach_window.tif'
manifest = out / 'kailua-beach-window-manifest.json'
if path.exists() or manifest.exists():
    raise FileExistsError('Refusing to overwrite existing beach window or manifest')
with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
    with rasterio.open('/vsicurl/' + URL) as src:
        window = from_bounds(*BOUNDS, transform=src.transform).round_offsets().round_lengths()
        data = src.read(1, window=window, masked=True)
        profile = src.profile.copy()
        profile.update(height=int(window.height), width=int(window.width), transform=src.window_transform(window),
                       driver='GTiff', compress='deflate', tiled=True)
        with rasterio.open(path, 'w', **profile) as dst:
            dst.write(data.filled(src.nodata), 1)
        info = {'url': URL, 'bounds_requested_lon_lat': BOUNDS, 'retrieved_utc': datetime.now(timezone.utc).isoformat(),
                'source_crs': str(src.crs), 'nodata': src.nodata, 'shape': list(data.shape),
                'valid_cells': int(data.count()), 'range_m': [float(data.min()), float(data.max())],
                'vertical_datum': 'local mean sea level; conversion to NAVD88 is unresolved',
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
manifest.write_text(json.dumps(info, indent=2)+'\n', encoding='utf-8')
print(json.dumps(info, indent=2))
