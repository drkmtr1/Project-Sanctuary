"""Compare actual NOAA land samples at the observed E1045 terrain opening."""
from contextlib import ExitStack
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import rasterio

ROOT=Path(__file__).resolve().parents[1]
origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
east0,north0=Transformer.from_crs('EPSG:4326','EPSG:6634',always_xy=True).transform(*origin)
locations=[(1045,-350),(1045,-360),(1045,-400),(1045,-500),(1045,-650),(1038,-350),(1053,-350)]
report={'coordinate_system':'local metres east/north from approximate project origin',
        'vertical_datum':'NOAA 10335 NAVD88 GEOID12B metres','samples':{},
        'limitations':'Point samples only; finite source values do not establish mesh coverage, a safe join or collision.'}
for filename in ('subset-manifest.json','aoi-manifest.json'):
 manifest=json.loads((ROOT/'data/raw/noaa_10335'/filename).read_text())
 with ExitStack() as stack:
  sources=[stack.enter_context(rasterio.open(ROOT/tile['path'])) for tile in manifest['tiles']]
  rows=[]
  for east,north in locations:
   x,y=east0+east,north0+north;values=[]
   for ds in sources:
    if ds.bounds.left<=x<=ds.bounds.right and ds.bounds.bottom<=y<=ds.bounds.top:
     value=next(ds.sample([(x,y)],masked=True))[0]
     if not np.ma.is_masked(value) and np.isfinite(value):values.append(float(value))
   rows.append({'east_m':east,'north_m':north,'heights_m':values})
  report['samples'][filename]=rows
out=ROOT/'reports/local/e1045-branch-source-samples.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
