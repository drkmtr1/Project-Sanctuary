"""Build a bounded visual foam guide around the current artistic water plane.

This is not a surveyed coastline or tide. Missing DEM cells stay missing; the
guide only affects shading of the existing ocean and never adds terrain.
"""
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import reproject
from pyproj import Transformer

root = Path(__file__).resolve().parents[1]
out = root/'data/derived/noaa_cudem_9428/artistic_foam_mask.png'
metadata = out.with_suffix('.json')
if out.exists() or metadata.exists():
    raise FileExistsError('Refusing to overwrite foam experiment')
manifest = json.loads((root/'data/raw/noaa_10335/subset-manifest.json').read_text())
origin = json.loads((root/'config/aoi.json').read_text())['origin_lon_lat']
e0,n0 = Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
bounds = (round(e0-100),round(n0-250),round(e0+400),round(n0+250))
sources = [rasterio.open(root/item['path']) for item in manifest['tiles']]
try:
    arr,transform = merge(sources,bounds=bounds,res=1,nodata=-9999,masked=True,resampling=Resampling.nearest)
finally:
    for source in sources:
        source.close()
height = arr[0].data
valid = ~np.ma.getmaskarray(arr[0]) & np.isfinite(height)
fallback = np.full(height.shape,-9999,dtype=np.float32)
with rasterio.open(root/'data/raw/noaa_cudem_9428/kailua_beach_window.tif') as source:
    reproject(rasterio.band(source,1),fallback,src_transform=source.transform,src_crs='EPSG:4326',src_nodata=source.nodata,
              dst_transform=transform,dst_crs='EPSG:6634',dst_nodata=-9999,resampling=Resampling.bilinear)
fallback_valid = np.isfinite(fallback) & (fallback != -9999)
land = (valid & (height > .76)) | (~valid & fallback_valid & (fallback > .76))
near = land.copy()
mask = np.zeros(height.shape,dtype=np.float32)
for distance in range(1,9):
    expanded = near.copy()
    for dy,dx in ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1)):
        shifted = np.roll(near,(dy,dx),(0,1))
        if dy>0: shifted[:dy,:]=False
        if dy<0: shifted[dy:,:]=False
        if dx>0: shifted[:,:dx]=False
        if dx<0: shifted[:,dx:]=False
        expanded |= shifted
    mask[expanded & ~near] = max(0,1-distance/9)
    near = expanded
mask[[0,-1],:] = 0
mask[:,[0,-1]] = 0
pixels = np.rint(mask*255).astype(np.uint8)
with rasterio.open(out,'w',driver='PNG',width=height.shape[1],height=height.shape[0],count=1,dtype='uint8') as dst:
    dst.write(pixels,1)
west,south,east,north = bounds
metadata.write_text(json.dumps({'bounds_epsg6634_m':bounds,'unreal_xy_offset_cm':[(e0-west)*100,(north-n0)*100],
    'unreal_xy_span_cm':[(east-west)*100,(north-south)*100],'water_height_cm':76,'foam_pixels':int(np.count_nonzero(pixels)),
    'limitations':'Artistic shading guide only; source datums are not aligned, missing data is not classified as ocean, and the current ocean elevation is not a measured tide.'},indent=2)+'\n',encoding='utf-8')
print('Artistic foam guide:',int(np.count_nonzero(pixels)),'pixels')
