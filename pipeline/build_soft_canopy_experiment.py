"""Make a coarse, artistic vegetation tint from the existing canopy mask.

This is a soft material guide, not mapped individual plants or land cover.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import rasterio

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--strength', type=float, default=.65)
args = parser.parse_args()
if not 0 < args.strength <= 1:
    raise ValueError('Strength must be in (0, 1]')
source = root / 'data/derived/noaa_ccap_2021/canopy_mask.png'
suffix = '' if args.strength == .65 else '_' + str(round(args.strength * 100))
out = root / ('data/derived/noaa_ccap_2021/canopy_soft_experiment' + suffix + '.png')
if out.exists():
    raise FileExistsError('Refusing to overwrite existing experiment')
with rasterio.open(source) as ds:
    data = ds.read(1).astype(np.float32) / 255
if data.shape != (2000, 2000):
    raise RuntimeError('Unexpected canopy mask dimensions')
# Coarsen to 20 m cells then bilinearly interpolate to avoid sharp painted edges.
coarse = data.reshape(100,20,100,20).mean(axis=(1,3))
coarse_centers = np.arange(100) * 20 + 9.5
pixels = np.arange(2000)
horizontal = np.asarray([np.interp(pixels,coarse_centers,row,left=0,right=0) for row in coarse],dtype=np.float32)
smooth = np.asarray([np.interp(pixels,coarse_centers,column,left=0,right=0) for column in horizontal.T],dtype=np.float32).T
red = np.clip(np.rint(smooth * args.strength * 255),0,255).astype(np.uint8)
rgb = np.zeros((3,2000,2000),dtype=np.uint8)
rgb[0] = red
with rasterio.open(out,'w',driver='PNG',width=2000,height=2000,count=3,dtype='uint8') as ds:
    ds.write(rgb)
(out.parent / ('canopy-soft-experiment' + suffix + '.json')).write_text(json.dumps({
    'source': str(source.relative_to(root)), 'coarse_cell_m':20, 'maximum_strength':args.strength,
    'limitations':'2021 vegetation classification blurred for visual blending; not surveyed ground cover, plant species or tree positions.'},indent=2)+'\n',encoding='utf-8')
print('Soft canopy mask written:', out)
