"""Stitch valid NOAA 1 m and 5 m samples along the west preview seam.

Only segments with existing triangles on both sides are bridged. No-data cells
are not filled and this does not stitch the other three sides of the patch.
"""
import json
from pathlib import Path
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.merge import merge
from rasterio.enums import Resampling

ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'data/raw/noaa_10335/subset-manifest.json').read_text())
origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
e0,n0=Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
bounds=(round(e0-100),round(n0-250),round(e0+400),round(n0+250))
ds=[rasterio.open(ROOT/t['path']) for t in manifest['tiles']]
try:
 fine,tf=merge(ds,bounds=bounds,res=1,nodata=-9999,masked=True,resampling=Resampling.nearest)
 coarse,tc=merge(ds,res=5,nodata=-9999,masked=True,resampling=Resampling.nearest)
finally:
 for d in ds:d.close()
fine=fine[0];coarse=coarse[0]
fc=0
cc=int(np.floor((bounds[0]-tc.c)/tc.a-0.5))
if cc<1 or cc>=coarse.shape[1]:raise ValueError('No coarse edge')
fx,_=tf*(fc+0.5,0.5); cx,_=tc*(cc+0.5,0.5)
if not cx<bounds[0]<=fx:raise ValueError('Unexpected west edge alignment')
vertices=[];faces=[];segments=0; skipped=0
for cr in range(coarse.shape[0]-1):
 _,top=tc*(cc+0.5,cr+0.5);_,bottom=tc*(cc+0.5,cr+1.5)
 fr0=round((top-tf.f)/tf.e-0.5);fr1=round((bottom-tf.f)/tf.e-0.5)
 if fr0<0 or fr1>=fine.shape[0] or fr1-fr0!=5:continue
 if (np.ma.getmaskarray(coarse)[cr:cr+2,cc-1:cc+1].any() or
     np.ma.getmaskarray(fine)[fr0:fr1+1,fc:fc+2].any()):
  skipped+=1;continue
 points=[(cx,top,float(coarse[cr,cc])),(cx,bottom,float(coarse[cr+1,cc]))]
 for fr in range(fr0,fr1+1):
  x,y=tf*(fc+0.5,fr+0.5);points.append((x,y,float(fine[fr,fc])))
 start=len(vertices)+1;vertices.extend(points)
 # East-facing strip: use a fan from the coarse top to each fine edge segment.
 for j in range(2,len(points)-1):faces.append((start,start+j+1,start+j))
 faces.append((start,start+1,start+len(points)-1));segments+=1
out=ROOT/'data/derived/noaa_10335_shore';out.mkdir(parents=True,exist_ok=True)
with (out/'west_seam.obj').open('w',encoding='ascii',newline='\n') as f:
 f.write('# NOAA 10335 valid-data west seam; metres, NAVD88 GEOID12B\n')
 for x,y,z in vertices:f.write(f'v {x-e0:.3f} {y-n0:.3f} {z:.3f}\n')
 for a,b,c in faces:f.write(f'f {a} {b} {c}\n')
meta={'valid_segments':segments,'skipped_nodata_segments':skipped,'triangles':len(faces),'seam_width_m':round(fx-cx,3),
      'limits':'West edge only; skips segments where either neighboring source surface has missing vertices; remaining edges unstitched.'}
(out/'west-seam.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8');print(json.dumps(meta,indent=2))
