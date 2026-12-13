"""Generate a 10 m provisional CUDEM seafloor mesh for water experiments.

Only negative, valid source heights are emitted. The mesh uses local MSL and
is not aligned to the NAVD88 land terrain. No collision is intended.
"""
import json,math
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import reproject,Resampling
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'data/derived/noaa_cudem_9428'
if any((out/name).exists() for name in ('bay_seabed_10m.obj','bay_seabed_10m.json')):
 raise RuntimeError('Refusing to overwrite an existing seabed or manifest')
meta=json.loads((ROOT/'data/derived/noaa_cudem_9428/bay_depth_20m.json').read_text())
west,south,east,north=meta['bounds_epsg6634_m'];res=10
width=math.ceil((east-west)/res);height=math.ceil((north-south)/res)
t=from_origin(west,north,res,res);z=np.full((height,width),-9999,dtype=np.float32)
with rasterio.open(ROOT/'data/raw/noaa_cudem_9428/kailua_bay_window.tif') as src:
 reproject(rasterio.band(src,1),z,src_transform=src.transform,src_crs='EPSG:4326',src_nodata=src.nodata,dst_transform=t,dst_crs='EPSG:6634',dst_nodata=-9999,resampling=Resampling.bilinear)
valid=np.isfinite(z)&(z!=-9999)&(z<0)
indices=np.zeros(z.shape,dtype=np.int32);indices[valid]=np.arange(1,int(valid.sum())+1)
origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat'];e0,n0=Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
out.mkdir(parents=True,exist_ok=True);faces=0
with (out/'bay_seabed_10m.obj').open('w',encoding='ascii',newline='\n') as f:
 f.write('# Provisional NOAA CUDEM bathymetry, metres local MSL; no collision\n')
 for row,col in zip(*np.nonzero(valid)):
  x,y=t*(int(col)+.5,int(row)+.5);f.write(f'v {x-e0:.3f} {y-n0:.3f} {z[row,col]:.3f}\n')
 for row in range(height-1):
  for col in range(width-1):
   a,b,c,d=indices[row,col],indices[row,col+1],indices[row+1,col],indices[row+1,col+1]
   if a and b and c and d:f.write(f'f {a} {c} {b}\nf {b} {c} {d}\n');faces+=2
r={'source':meta['source'],'resolution_m':10,'valid_vertices':int(valid.sum()),'triangles':faces,'datum':'local MSL','limits':'Negative source elevations only; nodata, zero/positive cells, and outside coverage omitted. No NAVD88 transform or collision.'}
(out/'bay_seabed_10m.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,indent=2))
