"""Plan a small mixed-canopy test from the park's existing public data."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, shape

from plan_m01_park_vegetation_trial import CANOPY, PARK, ROOT, WATER, classes, stamp


SAVED=ROOT/'reports/local/m01-park-five-saved'
ROUTE=SAVED/'walk-radeon/candidate/frames.csv'
SCENE=SAVED/'reopened/day-scene.json'
CAMERAS=SAVED/'reopened/day-cameras.json'
OUTPUT=ROOT/'reports/local/m01-park-canopy-density-plan.json'
BANDS={'north':(-270.,-115.),'central':(-115.,95.),'south':(95.,365.)}
LOOKS={'west-sea':(-117.,186.,315.,-17.),'beach-sea':(216.,-17.,98.,-17.),
    'islands':(266.990641,-57.813487,88.,-13.),'east-sea':(462.,-139.,86.,-12.)}
SEED=51031
MARGIN={'tree':6.5,'scrub':3.}


def angles(vectors):
    return np.degrees(np.arctan2(vectors[:,0],vectors[:,1]))


def offset_angle(angle,heading):
    return np.abs((angle-heading+180.)%360.-180.)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args=parser.parse_args()
    origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
    t=Transformer.from_crs(4326,6634,always_xy=True)
    shift=np.array(t.transform(*origin))
    boundary=shape(json.loads(PARK.read_text())['geometry'])
    park=translate(shapely.transform(boundary,t.transform,interleaved=False),*list(-shift))
    with ROUTE.open(encoding='utf-8-sig',newline='') as stream:
        route=LineString([(float(row['east_m']),float(row['north_m'])) for row in csv.DictReader(stream)])
    view_cameras=json.loads(CAMERAS.read_text())
    inventory=json.loads(SCENE.read_text())['meshes']
    existing=np.array([(item['position'][0]/100.,-item['position'][1]/100.) for item in inventory
        if any(tag in item['asset'].lower() for tag in ('/searsia/','/islandtree0','/coconutpalm/'))])
    west,south,east,north=park.bounds
    mesh=np.meshgrid(np.arange(np.ceil(west),east,3.),np.arange(np.ceil(south),north,3.))
    cells=np.column_stack([grid.ravel() for grid in mesh])
    points=shapely.points(cells)
    inside=shapely.contains(park,points)
    cells,points=cells[inside],points[inside]
    within=shapely.distance(park.boundary,points)
    path_distance=shapely.distance(route,points)
    station=shapely.line_locate_point(route,points)
    on_path=shapely.get_coordinates(shapely.line_interpolate_point(route,station))
    ahead=shapely.get_coordinates(shapely.line_interpolate_point(route,np.minimum(route.length,station+8.)))
    back=shapely.get_coordinates(shapely.line_interpolate_point(route,np.maximum(0.,station-8.)))
    tangent=ahead-back
    delta=cells-on_path
    inland=tangent[:,0]*delta[:,1]-tangent[:,1]*delta[:,0]<0.
    trees_case=np.linalg.norm(cells[:,None,:]-existing[None,:,:],axis=2).min(axis=1)
    ring=np.deg2rad(np.arange(0.,360.,45.))
    output={}
    rng=np.random.default_rng(SEED)
    for kind,meters in MARGIN.items():
        positions=[cells,*[cells+meters*np.array([np.cos(angle),np.sin(angle)]) for angle in ring]]
        support=np.array([classes(CANOPY,cell,shift) for cell in positions])
        dry=np.all(np.array([classes(WATER,cell,shift) for cell in positions])==0,axis=0)
        wanted=1 if kind=='tree' else 2
        matches=np.mean(support==wanted,axis=0)
        acceptable=(support[0]==wanted)&(matches>=.44)&dry&inland&(within>=meters+2.) & (
            path_distance>=meters+11.)&(trees_case>=meters+(3.5 if kind=='tree' else .5))
        for e,n,heading,_ in LOOKS.values():
            direction=cells-np.array([e,n])
            distance=np.linalg.norm(direction,axis=1)
            slop=np.degrees(np.arcsin(np.clip(meters/np.maximum(distance,.1),0.,1.)))
            acceptable &= (offset_angle(angles(direction),heading)>41.+slop)
        output[kind]={}
        for band,(low,high) in BANDS.items():
            e,n,_,heading,_=view_cameras[band]
            direction=cells-np.array([e,n])
            distance=np.linalg.norm(direction,axis=1)
            bearing=offset_angle(angles(direction),heading)
            selection=acceptable&(cells[:,0]>=low)&(cells[:,0]<high)&(distance>=17.)&(distance<=115.)&(bearing<=38.)
            ranking=30.*matches-.22*distance-.5*bearing+rng.uniform(0.,4.,len(cells))
            ordered=np.argsort(-ranking)
            result=[]
            for j in ordered[selection[ordered]][:60]:
                result.append(dict(east_m=float(cells[j,0]),north_m=float(cells[j,1]),canopy_class=wanted,
                    footprint_class_fraction=float(matches[j]),route_center_m=float(path_distance[j]),
                    boundary_center_m=float(within[j]),existing_center_m=float(trees_case[j]),
                    variant=int(rng.integers(0,2)),yaw=float(rng.uniform(0.,360.)),
                    scale=float(rng.uniform(.98,1.25) if kind=='tree' else rng.uniform(.63,.84))))
            output[kind][band]=result
    result=dict(sources={key:stamp(path) for key,path in (('park',PARK),('canopy',CANOPY),('water',WATER),
        ('walk',ROUTE),('scene',SCENE),('cameras',CAMERAS))},seed=SEED,protected_views=LOOKS,
        assumed_horizontal_footprint_m=MARGIN,candidates=output,
        limits='Canopy classes identify dated patches, rather than species or individual trees. '
               'Candidate locations require actual Unreal ground, view, crown and trunk checks.')
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print({tag:{band:len(rows) for band,rows in by_band.items()} for tag,by_band in output.items()})


if __name__=='__main__':
    main()
