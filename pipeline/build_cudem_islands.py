"""Produce provisional CUDEM land-only geometry; retain its original MSL heights."""
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer

root = Path(__file__).resolve().parents[1]
source = root / 'data/raw/noaa_cudem_9428/mokulua_window.tif'
output = root / 'data/derived/noaa_cudem_9428'
output.mkdir(parents=True, exist_ok=True)
origin = json.loads((root / 'config/aoi.json').read_text())['origin_lon_lat']
tr = Transformer.from_crs('EPSG:4326', 'EPSG:6634', always_xy=True)
e0, n0 = tr.transform(*origin)
with rasterio.open(source) as src:
    z = src.read(1, masked=True)
    valid = ~np.ma.getmaskarray(z) & np.isfinite(z.data) & (z.data > 0)
    rr, cc = np.nonzero(valid)
    lon, lat = rasterio.transform.xy(src.transform, rr, cc, offset='center')
    east, north = tr.transform(lon, lat)
    indices = np.zeros(z.shape, dtype=np.int32)
    indices[valid] = np.arange(1, len(rr)+1)
    faces = 0
    with (output / 'mokulua_land.obj').open('w', encoding='ascii', newline='\n') as f:
        f.write('# NOAA CUDEM provisional positive-MSL land; metres, X east Y north Z up\n')
        for e, n, height in zip(east, north, z.data[valid]):
            f.write(f'v {e-e0:.3f} {n-n0:.3f} {height:.3f}\n')
        for row in range(z.shape[0]-1):
            for col in range(z.shape[1]-1):
                a,b,c,d = indices[row,col],indices[row,col+1],indices[row+1,col],indices[row+1,col+1]
                if a and b and c and d:
                    f.write(f'f {a} {c} {b}\nf {b} {c} {d}\n')
                    faces += 2
meta = {'vertices': len(rr), 'triangles': faces, 'source': str(source.relative_to(root)),
        'origin_epsg6634': [e0,n0], 'datum': 'local mean sea level, unconverted',
        'limitations': 'positive-cell cutoff is approximate; no datum transform to NAVD88; no validated shoreline'}
(output / 'preview.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
print(json.dumps(meta,indent=2))
