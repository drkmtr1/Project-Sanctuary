"""Generate an isolated 1 m/5 m NOAA east-edge seam from supported samples.

No-data segments are left open; this is not installed until collision tested.
"""
import json
from pathlib import Path
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.merge import merge

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT/'data/raw/noaa_10335/subset-manifest.json').read_text())
origin = json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
e0,n0 = Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
bounds=(round(e0-100),round(n0-250),round(e0+400),round(n0+250))
datasets=[rasterio.open(ROOT/item['path']) for item in manifest['tiles']]
try:
    fine,tf=merge(datasets,bounds=bounds,res=1,nodata=-9999,masked=True,resampling=Resampling.nearest)
    coarse,tc=merge(datasets,res=5,nodata=-9999,masked=True,resampling=Resampling.nearest)
finally:
    for dataset in datasets: dataset.close()
fine,coarse=fine[0],coarse[0]
fm,cm=np.ma.getmaskarray(fine),np.ma.getmaskarray(coarse)
fc=fine.shape[1]-1
cc=int(np.ceil((bounds[2]-tc.c)/tc.a-0.5))
if cc < 0 or cc+1 >= coarse.shape[1]: raise ValueError('No coarse surface east of the patch')
fx,_=tf*(fc+0.5,0.5);cx,_=tc*(cc+0.5,0.5)
if not fx < bounds[2] < cx: raise ValueError('Unexpected east edge alignment')
vertices,faces=[],[]
segments=skipped=0
for cr in range(coarse.shape[0]-1):
    _,top=tc*(cc+0.5,cr+0.5);_,bottom=tc*(cc+0.5,cr+1.5)
    fr0=round((top-tf.f)/tf.e-0.5);fr1=round((bottom-tf.f)/tf.e-0.5)
    if fr0<0 or fr1>=fine.shape[0] or fr1-fr0!=5: continue
    if cm[cr:cr+2,cc:cc+2].any() or fm[fr0:fr1+1,fc-1:fc+1].any():
        skipped+=1;continue
    points=[(cx,top,float(coarse[cr,cc])),(cx,bottom,float(coarse[cr+1,cc]))]
    points.extend((*((tf*(fc+0.5,fr+0.5))),float(fine[fr,fc])) for fr in range(fr0,fr1+1))
    start=len(vertices)+1;vertices.extend(points)
    for j in range(2,len(points)-1): faces.append((start,start+j,start+j+1))
    faces.append((start,start+len(points)-1,start+1))
    segments+=1
if not segments: raise ValueError('No supported east-edge seam segments')
for a,b,c in faces:
    p,q,r=vertices[a-1],vertices[b-1],vertices[c-1]
    if (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])<=0:
        raise ValueError('Unexpected downward or degenerate triangle')
out=ROOT/'data/derived/noaa_10335_east_seam_experiment';out.mkdir(parents=True,exist_ok=True)
with (out/'east_seam.obj').open('w',encoding='ascii',newline='\n') as f:
    f.write('# NOAA 10335 supported east seam; metres, NAVD88 GEOID12B\n')
    for x,y,z in vertices:f.write(f'v {x-e0:.3f} {y-n0:.3f} {z:.3f}\n')
    for a,b,c in faces:f.write(f'f {a} {b} {c}\n')
meta={'valid_segments':segments,'skipped_nodata_segments':skipped,'triangles':len(faces),
      'seam_width_m':round(cx-fx,3),'datum':'NAVD88 GEOID12B',
      'limits':'Isolated east edge only; no-data remains open. Requires mesh incidence, collision and walking validation.'}
(out/'east-seam.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8');print(json.dumps(meta,indent=2))
