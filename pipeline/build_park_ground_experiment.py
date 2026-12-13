"""Make an artistic park-interior grass guide, not a land-cover classification."""
import json
import argparse
from pathlib import Path
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject
from pyproj import Transformer
import shapely
from shapely.geometry import shape

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--dry',action='store_true',help='Exclude classified water and its immediate surroundings')
args=parser.parse_args()
out=root/('data/derived/noaa_ccap_2021/park_ground_dry_experiment.png' if args.dry else 'data/derived/noaa_ccap_2021/park_ground_experiment.png')
meta=out.with_suffix('.json')
if out.exists() or meta.exists(): raise FileExistsError('Refusing to overwrite park trial')
lon,lat=json.loads((root/'config/aoi.json').read_text())['origin_lon_lat']
transformer=Transformer.from_crs(4326,6634,always_xy=True)
e0,n0=transformer.transform(lon,lat)
boundary=shape(json.loads((root/'data/raw/osm_kailua_park/park-boundary.geojson').read_text())['geometry'])
setback=10 if args.dry else 35
park=shapely.transform(boundary,transformer.transform,interleaved=False).buffer(-setback)
if park.is_empty: raise RuntimeError('No park interior after artistic setback')
grid=from_origin(e0-1000,n0+1000,1,1)
mask=rasterize([(park,1)],out_shape=(2000,2000),transform=grid,fill=0,dtype='uint8').astype(np.float32)
if args.dry:
    water=np.full(mask.shape,255,dtype=np.uint8)
    with rasterio.open(root/'data/raw/noaa_ccap_2021/water/kailua_water_window.tif') as src:
        reproject(rasterio.band(src,1),water,src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,
                  dst_transform=grid,dst_crs='EPSG:6634',dst_nodata=255,resampling=rasterio.enums.Resampling.nearest)
    # Exclude 30 m around 10 m cells containing classified water or missing data.
    wet=(water!=0).reshape(200,10,200,10).max(axis=(1,3))
    padded=np.pad(wet,3,constant_values=True)
    expanded=np.zeros_like(wet)
    for dy in range(7):
        for dx in range(7): expanded |= padded[dy:dy+200,dx:dx+200]
    mask *= ~np.repeat(np.repeat(expanded,10,axis=0),10,axis=1)
coarse=mask.reshape(100,20,100,20).mean(axis=(1,3))
centers=np.arange(100)*20+9.5
pixels=np.arange(2000)
horizontal=np.asarray([np.interp(pixels,centers,row,left=0,right=0) for row in coarse],dtype=np.float32)
smooth=np.asarray([np.interp(pixels,centers,column,left=0,right=0) for column in horizontal.T],dtype=np.float32).T
with rasterio.open(root/'data/derived/noaa_ccap_2021/canopy_soft_experiment_45.png') as ds:
    existing=ds.read(1).astype(np.float32)/255
strength=.8 if args.dry else .55
combined=np.maximum(existing,smooth*strength)
rgb=np.zeros((3,2000,2000),dtype=np.uint8)
rgb[0]=np.rint(np.clip(combined,0,1)*255).astype(np.uint8)
with rasterio.open(out,'w',driver='PNG',width=2000,height=2000,count=3,dtype='uint8') as ds: ds.write(rgb)
meta.write_text(json.dumps({'park_setback_m':setback,'smoothing_cell_m':20,'park_max_strength':strength,'water_exclusion_approx_m':30 if args.dry else None,
    'limitations':'Artistic tint inside a buffered OSM park polygon combined with 2021 canopy; optional 2021 water exclusion. Not mapped grass, a surveyed boundary, current land cover or public access assurance. Local-only pending NOAA and ODbL redistribution review.'},indent=2)+'\n',encoding='utf-8')
print('Park interior pixels:',int(mask.sum()),'maximum blend:',float(combined.max()))
