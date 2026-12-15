"""Select bounded illustrative dune planting within existing public park data."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import rasterio
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, shape


ROOT=Path(__file__).resolve().parents[1]
PARK=ROOT/'data/raw/osm_kailua_park/park-boundary.geojson'
CANOPY=ROOT/'data/raw/noaa_ccap_2021/kailua_canopy_window.tif'
WATER=ROOT/'data/raw/noaa_ccap_2021/water/kailua_water_window.tif'
ROUTE=ROOT/'reports/local/m01-west-zone-saved/walk-radeon/candidate/frames.csv'
SCENE=ROOT/'reports/local/m01-west-zone-saved/reopened/day-scene.json'
OUTPUT=ROOT/'reports/local/m01-west600-planting-plan.json'
POCKETS={'north':(-202.,130.),'central':(-43.,111.),'south':(157.,-39.)}
SEED=65019
RADIUS=15.


def stamp(path):
    return dict(path=path.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def classes(path,xy,offset):
    with rasterio.open(path) as source:
        transform=Transformer.from_crs(6634,source.crs,always_xy=True)
        pairs=zip(*transform.transform(*(xy+offset).T))
        return np.array([-1 if np.ma.is_masked(item[0]) else int(item[0]) for item in source.sample(pairs,masked=True)])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args=parser.parse_args()
    point=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
    transform=Transformer.from_crs(4326,6634,always_xy=True)
    offset=np.array(transform.transform(*point))
    polygon=shape(json.loads(PARK.read_text())['geometry'])
    park=translate(shapely.transform(polygon,transform.transform,interleaved=False),*list(-offset))
    with ROUTE.open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream))
    route=LineString([(float(p['east_m']),float(p['north_m'])) for p in rows])
    scene=json.loads(SCENE.read_text())
    labels=('Coconut palm','Grove coastal tree','Park cluster tree','Additional coastal tree','Illustrative coastal','Illustrative park shrub',
        'Illustrative ridge shrub','Sparse park palm')
    trees=np.array([(a['position'][0]/100.,-a['position'][1]/100.) for a in scene['meshes'] if a['label'].startswith(labels)])
    if len(rows)<10000 or len(trees)<15:
        raise RuntimeError('Expected the verified route and West600 vegetation inventory')
    rng=np.random.default_rng(SEED)
    pockets={}
    grid=np.arange(-RADIUS,RADIUS+1.,1.)
    delta=np.column_stack([values.ravel() for values in np.meshgrid(grid,grid)])
    for name,center in POCKETS.items():
        cells=np.asarray(center)+delta
        points=shapely.points(cells)
        distance=shapely.distance(route,points)
        park_buffer=shapely.distance(park.boundary,points)
        forest=classes(CANOPY,cells,offset)
        wet=classes(WATER,cells,offset)
        nearest=np.linalg.norm(cells[:,None,:]-trees[None,:,:],axis=2).min(axis=1)
        radius=np.linalg.norm(delta,axis=1)
        dry=(wet==0)&shapely.contains(park,points)&(park_buffer>=6.)&(radius<=RADIUS)
        pockets[name]={}
        for kind,allowed in (
            ('palm',dry&(forest==1)&(distance>=17.)&(nearest>=10.)),
            ('scrub',dry&(forest==2)&(distance>=8.)&(nearest>=2.8)),
        ):
            if kind=='palm' and name=='south':
                continue
            rank=radius+rng.uniform(0.,5.,len(cells))
            indexes=np.argsort(rank)
            result=[]
            for j in indexes[allowed[indexes]][:60]:
                point=cells[j].tolist()
                plant=dict(xy_m=point,canopy_class=int(forest[j]),park_margin_m=float(park_buffer[j]),
                    route_distance_m=float(distance[j]),existing_vegetation_distance_m=float(nearest[j]),
                    yaw_deg=float(rng.integers(0,360)),variant=int(rng.integers(0,2)))
                plant['scale']=float(rng.uniform(.83,1.05)) if kind=='palm' else float(rng.uniform(.55,.85))
                result.append(plant)
            if len(result)<(5 if kind=='palm' else 18):
                raise RuntimeError(f'Too little source-supported placement area in {name} for {kind}: {len(result)}')
            pockets[name][kind]=result
    result=dict(sources={type_:stamp(path) for type_,path in (
        ('park',PARK),('canopy',CANOPY),('water',WATER),('route',ROUTE),('scene',SCENE))},
        pockets=pockets,seed=SEED,park_center_m=POCKETS,
        limits='Illustrative park planting within the approximate crowdsourced polygon and dated NOAA land and canopy classes. '
               'No species or exact plant positions are inferred from either layer. Planting must be accepted by native terrain and footprint checks.')
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print({name:{kind:len(items) for kind,items in group.items()} for name,group in pockets.items()})


if __name__=='__main__':
    main()
