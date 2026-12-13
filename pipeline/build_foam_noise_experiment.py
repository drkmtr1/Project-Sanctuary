"""Generate a small periodic procedural noise texture for a local foam trial."""
from pathlib import Path
import numpy as np
import rasterio

root = Path(__file__).resolve().parents[1]
out = root/'data/derived/noaa_cudem_9428/foam_noise_experiment.png'
if out.exists():
    raise FileExistsError('Refusing to overwrite foam noise')
rng = np.random.default_rng(20261212)
size = 256
total = np.zeros((size,size),dtype=np.float32)
weight_sum = 0.0
for count,weight in ((4,1.0),(8,.6),(16,.35),(32,.2)):
    lattice = rng.random((count,count),dtype=np.float32)
    coordinate = np.arange(size)*count/size
    i = np.floor(coordinate).astype(int)
    t = coordinate-i
    t = t*t*(3-2*t)
    a = lattice[i[:,None],i[None,:]]
    b = lattice[i[:,None],(i[None,:]+1)%count]
    c = lattice[(i[:,None]+1)%count,i[None,:]]
    d = lattice[(i[:,None]+1)%count,(i[None,:]+1)%count]
    blend = (a*(1-t[None,:])+b*t[None,:])*(1-t[:,None])+(c*(1-t[None,:])+d*t[None,:])*t[:,None]
    total += blend*weight
    weight_sum += weight
pixels = np.rint(np.clip(total/weight_sum,0,1)*255).astype(np.uint8)
with rasterio.open(out,'w',driver='PNG',width=size,height=size,count=1,dtype='uint8') as ds:
    ds.write(pixels,1)
print('Generated periodic foam noise:', out)
