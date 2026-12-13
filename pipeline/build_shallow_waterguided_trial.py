"""Bridge NOAA 10335 no-data holes with provisional CUDEM positive elevations.

Only quads missing a 10335 corner and having all four available after fallback
are emitted. Heights from two unaligned vertical datums meet at these edges.
"""
import json
import argparse
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import reproject

ROOT = Path(__file__).resolve().parents[1]
from rasterio.fill import fillnodata
parser=argparse.ArgumentParser()
parser.add_argument('--submerged-experiment',action='store_true',help='Include CUDEM depths to -3 m in a separate visual-only mesh')
args=parser.parse_args()
if not args.submerged_experiment: raise RuntimeError('This candidate requires --submerged-experiment')
manifest = json.loads((ROOT / 'data/raw/noaa_10335/subset-manifest.json').read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
e0, n0 = Transformer.from_crs(4326, 6634, always_xy=True).transform(*origin)
bounds = (round(e0-100), round(n0-250), round(e0+400), round(n0+250))
datasets = [rasterio.open(ROOT / tile['path']) for tile in manifest['tiles']]
try:
    arr, transform = merge(datasets, bounds=bounds, res=1, nodata=-9999, masked=True, resampling=Resampling.nearest)
finally:
    for ds in datasets:
        ds.close()
base = arr[0].data
valid = ~np.ma.getmaskarray(arr[0]) & np.isfinite(base)
fallback = np.full(base.shape, -9999, dtype=np.float32)
with rasterio.open(ROOT / 'data/raw/noaa_cudem_9428/kailua_beach_window.tif') as src:
    reproject(rasterio.band(src, 1), fallback, src_transform=src.transform, src_crs='EPSG:4326',
              src_nodata=src.nodata, dst_transform=transform, dst_crs='EPSG:6634',
              dst_nodata=-9999, resampling=Resampling.bilinear)
fill = ~valid & np.isfinite(fallback) & (fallback > (-3 if args.submerged_experiment else 0))
# Artistic local seam correction: estimate the land/CUDEM height mismatch
# where both are available, limit its influence by restricting interpolation to
# 20 cells. This is not a vertical-datum conversion or surveyed seabed.
overlap = valid & np.isfinite(fallback) & (fallback > -100)
delta = np.where(overlap, np.clip(base-fallback, -1.0, 1.0), 0).astype('float32')
correction = fillnodata(delta, mask=overlap.astype('uint8'), max_search_distance=20, smoothing_iterations=1)
# Taper the local correction to zero over 20 one-metre grid steps. Four-neighbour
# distance is a bounded artistic guide, not a measured underwater surface.
reached = overlap.copy()
distance = np.full(base.shape, 21, dtype=np.float32)
distance[reached] = 0
for step in range(1, 21):
    expanded = reached.copy()
    expanded[1:,:] |= reached[:-1,:]; expanded[:-1,:] |= reached[1:,:]
    expanded[:,1:] |= reached[:,:-1]; expanded[:,:-1] |= reached[:,1:]
    distance[expanded & ~reached] = step
    reached = expanded
correction *= np.maximum(0, 1 - distance / 20)
heights = np.where(valid, base, fallback + correction)
# Dated classification guides an artistic, feathered depth cap for *new* fill
# only. It is not a surveyed shoreline and never changes existing lidar cells.
classes=np.full(base.shape,255,dtype=np.uint8)
with rasterio.open(ROOT/'data/raw/noaa_ccap_2021/water/kailua_water_window.tif') as water:
    reproject(rasterio.band(water,1),classes,src_transform=water.transform,src_crs=water.crs,
              dst_transform=transform,dst_crs='EPSG:6634',dst_nodata=255,resampling=Resampling.nearest)
water=classes==1
reached=~water; water_distance=np.full(base.shape,9,dtype=np.float32);water_distance[reached]=0
for step in range(1,9):
    grown=reached.copy();grown[1:,:]|=reached[:-1,:];grown[:-1,:]|=reached[1:,:];grown[:,1:]|=reached[:,:-1];grown[:,:-1]|=reached[:,1:]
    water_distance[grown & ~reached]=step;reached=grown
cap=.825-.25*np.minimum(water_distance/8,1)
heights=np.where(fill & water,np.minimum(heights,cap),heights)
available = valid | fill
quad = (available[:-1,:-1] & available[1:,:-1] & available[:-1,1:] & available[1:,1:] &
        ~(valid[:-1,:-1] & valid[1:,:-1] & valid[:-1,1:] & valid[1:,1:]))
used = np.zeros(base.shape, dtype=bool)
used[:-1,:-1] |= quad; used[1:,:-1] |= quad; used[:-1,1:] |= quad; used[1:,1:] |= quad
indices = np.zeros(base.shape, dtype=np.int32)
indices[used] = np.arange(1, int(used.sum())+1)
out = ROOT / 'data/derived/noaa_cudem_9428'
out.mkdir(parents=True, exist_ok=True)
stem='shore_gap_waterguided_trial'
if (out / (stem+'.obj')).exists(): raise RuntimeError('Refusing to overwrite trial output')
with (out / (stem+'.obj')).open('w', encoding='ascii', newline='\n') as f:
    f.write('# Provisional CUDEM gap fill: mixed vertical datums; no unverified extrapolation\n')
    for row, col in zip(*np.nonzero(used)):
        x,y = transform * (int(col)+0.5, int(row)+0.5)
        f.write(f'v {x-e0:.3f} {y-n0:.3f} {heights[row,col]:.3f}\n')
    for row,col in zip(*np.nonzero(quad)):
        a,b,c,d = indices[row,col],indices[row,col+1],indices[row+1,col],indices[row+1,col+1]
        f.write(f'f {a} {c} {b}\nf {b} {c} {d}\n')
meta={'filled_source_cells':int(fill.sum()),'vertices':int(used.sum()),'triangles':int(quad.sum())*2,
      'source_bounds_epsg6634_m':bounds,'method':'CUDEM > -3 m fills NOAA 10335 nodata; existing lidar retained; capped ±1 m 20-cell seam blend; feathered 2021 C-CAP water-class depth cap',
      'limitation':'Artistic <=1 m seam adjustment, 20 m tapered interpolation, feathered 2021 water-class depth cap; not a datum transformation or surveyed shoreline. Collision and visuals require verification'}
metadata_name=stem+'.json'
(out / metadata_name).write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
print(json.dumps(meta,indent=2))
