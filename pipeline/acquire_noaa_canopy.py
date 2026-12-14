"""Acquire a bounded 2021 NOAA C-CAP Honolulu canopy window by HTTP ranges.

This is a land-cover input for rendering, not training or evaluating a machine
learning model. NOAA's use restriction and citation are recorded alongside it.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.windows import from_bounds, Window
from rasterio.warp import transform_bounds

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--water', action='store_true', help='Acquire the companion water-classification window')
parser.add_argument('--lanikai', action='store_true', help='Acquire a separate bounded Lanikai water guide')
args = parser.parse_args()
if args.lanikai and not args.water:
    raise RuntimeError('--lanikai currently applies only to the water guide')
layer = 'water' if args.water else 'canopy'
URL = ('https://ocmgeodatastor1.blob.core.windows.net/ccap/bulk_download/'
       'C-CAP_High-Resolution_Data/Initial_C-CAP_High-Resolution_Land_Cover_Layers/'
       f'{layer.title()}/Pacific/hi_honolulu_2021_ccap_v2_hires_{layer}.tif')
INDEX = URL.rsplit('/', 1)[0] + '/index.html'
out = ROOT / 'data/raw/noaa_ccap_2021' / ('water' if args.water else '')
out.mkdir(parents=True, exist_ok=True)
target = out / (f'lanikai_{layer}_window.tif' if args.lanikai else f'kailua_{layer}_window.tif')
if target.exists():
    raise RuntimeError(f'Refusing to replace existing source window: {target}')
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
easting, northing = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
bounds = ((easting + 950, northing - 850, easting + 1600, northing - 250)
          if args.lanikai else (easting - 1000, northing - 1000, easting + 1000, northing + 1000))
with urlopen(Request(URL, method='HEAD'), timeout=30) as response:
    source_etag = response.headers.get('ETag')
with urlopen(Request(URL, headers={'Range': 'bytes=0-16383'}), timeout=30) as response:
    if response.status != 206 or len(response.read()) != 16384:
        raise RuntimeError('Server did not honor byte-range request')
with urlopen(URL + '.aux.xml', timeout=30) as response:
    aux = response.read()
with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif'):
    with rasterio.open('/vsicurl/' + URL) as source:
        if source.crs.to_epsg() != 32604 or source.count != 1 or not source.is_tiled:
            raise RuntimeError('Unexpected source layout or CRS; inspect before proceeding')
        projected = transform_bounds('EPSG:6634', source.crs, *bounds, densify_pts=21)
        window = from_bounds(*projected, transform=source.transform).round_offsets().round_lengths()
        window = window.intersection(Window(0, 0, source.width, source.height))
        values = source.read(1, window=window)
        if not set(np.unique(values)).issubset({0, 1} if args.water else {0, 1, 2}):
            raise RuntimeError('Unexpected class values; inspect metadata before using')
        profile = source.profile.copy()
        profile.update(driver='GTiff', height=values.shape[0], width=values.shape[1],
                       transform=source.window_transform(window), compress='deflate', tiled=True)
        with rasterio.open(target, 'w', **profile) as destination:
            destination.write(values, 1)
        source_crs = source.crs.to_string()
aux_path=out / ('lanikai_source.tif.aux.xml' if args.lanikai else 'source.tif.aux.xml')
if aux_path.exists() and aux_path.read_bytes()!=aux:raise RuntimeError('Existing source metadata differs')
if not aux_path.exists():aux_path.write_bytes(aux)
classes, counts = np.unique(values, return_counts=True)
report = {'source_url': URL, 'index_and_use_restriction': INDEX, 'source_etag': source_etag,
          'source_crs': source_crs, 'requested_bounds_epsg6634_m': bounds,
          'shape': list(values.shape), 'class_counts': {str(int(k)): int(v) for k, v in zip(classes, counts)},
          'classes': ({'0': 'not mapped open water', '1': 'open water'} if args.water else
                      {'0': 'unclassified/non-canopy', '1': 'mixed forest', '2': 'scrub/shrub'}),
          'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
          'limitations': ('2021 classification, not a surveyed shoreline or water level. ' if args.water else
                          '2021 classification; not individual trees, species, height, current land cover, or a surveyed shoreline. ') +
                         'NOAA restricts ML uses; do not use this data for ML.'}
metadata=out / ('lanikai-window-metadata.json' if args.lanikai else 'window-metadata.json')
if metadata.exists():raise RuntimeError(f'Refusing to replace metadata: {metadata}')
metadata.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
