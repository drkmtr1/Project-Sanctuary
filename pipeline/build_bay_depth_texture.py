"""Build a georeferenced, explicitly provisional CUDEM water-depth texture.

Red encodes 0..20 m depth; green records valid source coverage. Sea level is
CUDEM local MSL, which has not been aligned to the scene's NAVD88 terrain.
"""
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject,transform_bounds,Resampling
from pyproj import Transformer

ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'data/derived/noaa_cudem_9428'
if any((out/name).exists() for name in ('bay_depth_20m.png','bay_depth_20m.json')):
 raise RuntimeError('Refusing to overwrite existing depth guide or manifest')
srcpath=ROOT/'data/raw/noaa_cudem_9428/kailua_bay_window.tif'
origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
e0,n0=Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
with rasterio.open(srcpath) as src:
 bounds=transform_bounds('EPSG:4326','EPSG:6634',*src.bounds,densify_pts=21)
 width,height=1024,768;transform=from_bounds(*bounds,width,height)
 z=np.full((height,width),-9999,dtype=np.float32)
 reproject(rasterio.band(src,1),z,src_transform=src.transform,src_crs='EPSG:4326',src_nodata=src.nodata,
           dst_transform=transform,dst_crs='EPSG:6634',dst_nodata=-9999,resampling=Resampling.bilinear)
 valid=np.isfinite(z)&(z!=-9999)
 depth=np.clip(-z/20,0,1)
 rgb=np.zeros((3,height,width),dtype=np.uint8);rgb[0]=np.where(valid,np.round(depth*255),0).astype(np.uint8)
 # Feather valid coverage near gaps and the rectangle edge. Clamped sampling
 # outside the rectangle therefore falls back to the baseline water color.
 interior=valid.copy();interior[0,:]=False;interior[-1,:]=False;interior[:,0]=False;interior[:,-1]=False
 distance=np.zeros((height,width),dtype=np.uint8)
 for step in range(1,33):
  distance[interior]=step
  interior &= np.roll(interior,1,0)&np.roll(interior,-1,0)&np.roll(interior,1,1)&np.roll(interior,-1,1)
 rgb[1]=np.round(distance.astype(np.float32)*(255/32)).astype(np.uint8)
out.mkdir(parents=True,exist_ok=True)
with rasterio.open(out/'bay_depth_20m.png','w',driver='PNG',width=width,height=height,count=3,dtype='uint8') as dst:dst.write(rgb)
west,south,east,north=bounds
meta={'source':'data/raw/noaa_cudem_9428/kailua_bay_window.tif','bounds_epsg6634_m':list(bounds),
      'unreal_xy_offset_cm':[(e0-west)*100,(north-n0)*100],
      'unreal_xy_span_cm':[(east-west)*100,(north-south)*100],
      'encoding':'R: depth 0..20 m maps to 0..255; G: feathered coverage validity; texture V is south-positive',
      'valid_pixels':int(valid.sum()),'pixels':width*height,'datum':'CUDEM local MSL, unaligned to NAVD88',
      'limitations':'Color preview only; bilinear sampling, 8-bit quantization, no tidal model, no extrapolated bathymetric depths.'}
(out/'bay_depth_20m.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8');print(json.dumps(meta,indent=2))
