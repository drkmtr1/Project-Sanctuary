"""Build a larger bounded, artistic shoreline-foam shading guide.

It combines supported NOAA 10335 terrain with CUDEM fallback where 10335 is
missing. It does not create terrain, classify missing cells as ocean, or
establish a tide, current shoreline, or vertical-datum conversion.
"""
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import reproject
from pyproj import Transformer

root=Path(__file__).resolve().parents[1]
out=root/'data/derived/noaa_cudem_9428/artistic_foam_extended.png'
meta=out.with_suffix('.json')
if out.exists() or meta.exists(): raise FileExistsError('Refusing to overwrite extended foam guide')
manifest=json.loads((root/'data/raw/noaa_10335/aoi-manifest.json').read_text())
origin=json.loads((root/'config/aoi.json').read_text())['origin_lon_lat']
e0,n0=Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
bounds=(round(e0-800),round(n0-1000),round(e0+2200),round(n0+1000))
sources=[]
for item in manifest['tiles']:
    ds=rasterio.open(root/item['path']); b=ds.bounds
    if b.right>=bounds[0] and b.left<=bounds[2] and b.top>=bounds[1] and b.bottom<=bounds[3]: sources.append(ds)
    else: ds.close()
if not sources: raise RuntimeError('No NOAA sources intersect guide')
try:
    arr,transform=merge(sources,bounds=bounds,res=1,nodata=-9999,masked=True,resampling=Resampling.nearest)
finally:
    for ds in sources: ds.close()
height=arr[0].data
valid=~np.ma.getmaskarray(arr[0]) & np.isfinite(height)
fallback=np.full(height.shape,-9999,dtype=np.float32)
with rasterio.open(root/'data/raw/noaa_cudem_9428/kailua_bay_window.tif') as src:
    reproject(rasterio.band(src,1),fallback,src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,
              dst_transform=transform,dst_crs='EPSG:6634',dst_nodata=-9999,resampling=Resampling.bilinear)
fallback_valid=np.isfinite(fallback)&(fallback!=-9999)
# The lowered Lanikai patch is approximated as 0.70 m; its transitional mesh
# is not reproduced exactly in this visual guide.
cols=np.arange(height.shape[1])+bounds[0]+.5-e0
rows=n0-(bounds[3]-(np.arange(height.shape[0])+.5))
in_lanikai=(rows[:,None]>=345)&(rows[:,None]<=465)&(cols[None,:]>=1150)&(cols[None,:]<=1280)
water=np.where(in_lanikai,.70,.76)
land=(valid&(height>water))|(~valid&fallback_valid&(fallback>water))
near=land.copy(); mask=np.zeros(height.shape,dtype=np.float32)
for distance in range(1,9):
    expanded=near.copy()
    for dy,dx in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
        shifted=np.roll(near,(dy,dx),(0,1))
        if dy>0: shifted[:dy,:]=False
        if dy<0: shifted[dy:,:]=False
        if dx>0: shifted[:,:dx]=False
        if dx<0: shifted[:,dx:]=False
        expanded |= shifted
    mask[expanded&~near]=max(0,1-distance/9)
    near=expanded
# Fade at the dataset window boundary so a finite guide has no hard edge.
edge=np.minimum.reduce(np.broadcast_arrays(np.arange(height.shape[0])[:,None],
    (height.shape[0]-1-np.arange(height.shape[0]))[:,None],np.arange(height.shape[1])[None,:],
    (height.shape[1]-1-np.arange(height.shape[1]))[None,:]))
mask*=np.clip(edge/50,0,1)
pixels=np.rint(np.clip(mask,0,1)*255).astype(np.uint8)
with rasterio.open(out,'w',driver='PNG',width=height.shape[1],height=height.shape[0],count=1,dtype='uint8') as dst: dst.write(pixels,1)
west,south,east,north=bounds
meta.write_text(json.dumps({'bounds_epsg6634_m':bounds,'unreal_xy_offset_cm':[(e0-west)*100,(north-n0)*100],
    'unreal_xy_span_cm':[(east-west)*100,(north-south)*100],'shape':list(height.shape),'foam_pixels':int(np.count_nonzero(pixels)),
    'edge_fade_m':50,'limitations':'Artistic shading guide only; source datums and dates differ, missing data is not classified as water, and the Lanikai water transition is approximate.'},indent=2)+'\n',encoding='utf-8')
print('Extended foam guide:',height.shape,'pixels:',int(np.count_nonzero(pixels)))
