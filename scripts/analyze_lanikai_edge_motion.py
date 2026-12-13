"""Count dark pixels in a fixed crop of sampled baseline and candidate frames.

This is an image heuristic, not a continuous temporal or full-coast test.
Run with the project GIS virtual environment (rasterio and numpy required).
"""
import json
import warnings
from pathlib import Path
import numpy as np
import rasterio
from rasterio.errors import NotGeoreferencedWarning

root=Path(__file__).resolve().parents[1];result={}
warnings.filterwarnings('ignore',category=NotGeoreferencedWarning)
for tag in ('baseline','candidate'):
    files=sorted((root/'reports/local'/('lanikai-edge-motion-'+tag)).glob('*.png'))
    if len(files)!=20:raise RuntimeError('Expected 20 frames for '+tag)
    counts=[]
    for file in files:
        with rasterio.open(file) as image:
            a=image.read([1,2,3]);height,width=a.shape[1:]
            a=a[:,int(height*.30):int(height*.90),int(width*.45):int(width*.90)]
        counts.append(int(((a[0]<30)&(a[1]<80)&(a[2]<85)).sum()))
    result[tag]={'counts':counts,'min':min(counts),'max':max(counts)}
out=root/'reports/local/lanikai-edge-motion-analysis.json'
out.write_text(json.dumps({'results':result,'limitation':'Threshold-based pixels in a fixed crop, discrete captured frames with differing phases; not the owner screenshot or all coast.'},indent=2)+'\n')
print(json.dumps(result))
