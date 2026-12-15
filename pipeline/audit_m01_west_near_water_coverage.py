"""Check source terrain and near-water bounds for the west diagonal comparison."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, shape

import audit_m01_beach_traverse as walk
from build_m01_central_shore_transition import bake


OLD = (-120.,1320.,-552.,360.)  # West, east, south, north.
TRIAL = (-1080.,1320.,-552.,744.)
BOUNDED = (-600.,1320.,-552.,360.)
TILE = 24.
ROUTE = walk.ROOT/'reports/local/m01-varied-swash-saved/walk-radeon/candidate/frames.csv'
WADING = ((-970.,610.),(-990.,590.),(-1040.,690.))
OUTPUT = walk.ROOT/'reports/local/m01-west-near-water-coverage.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def terrain_section():
    west,east,south,north=-121.,-119.,189.,220.
    step=.1
    bake.BOUNDS = (west,south,east,north)
    bake.CELL_M = step
    sections={}
    sources=('Trial_ContinuousCoarse','Trial_LanikaiBedReplacementCoast')
    for name in sources:
        path=walk.RECEIVERS[name]
        points,faces=bake.read_mesh(path)
        profile=np.full((round((north-south)/step),round((east-west)/step)),-np.inf)
        count=bake.rasterize_top(profile,points,faces)
        sections[name]=dict(path=path.relative_to(walk.ROOT).as_posix(),sha256=sha(path),
            tris_in_raster_bounding_sample=count,visited_cells=int(np.isfinite(profile).sum()))
        if name=='Trial_LanikaiBedReplacementCoast':
            left,right=profile[:,9],profile[:,10]
            valid=np.isfinite(left)&np.isfinite(right)
            if valid.sum()!=len(left):
                raise RuntimeError('The installed bed did not cover the full local cross-section')
            sections[name].update(paired_sections=int(valid.sum()),
                west_edge_sample_east_m=-120.05, east_edge_sample_east_m=-119.95,
                n_limits_m=[south+step/2.,north-step/2.],
                maximum_z_delta_m=float(np.max(np.abs(left-right))),
                elevation_limits_m=[float(np.minimum(left,right).min()),float(np.maximum(left,right).max())])
    return sections


def relocated_contact():
    west,south,east,north=-610.,334.,-590.,350.
    cell=.5
    bake.BOUNDS=west,south,east,north
    bake.CELL_M=cell
    name='Trial_ContinuousCoarse'
    path=walk.RECEIVERS[name]
    vertices,faces=bake.read_mesh(path)
    heights=np.full((round((north-south)/cell),round((east-west)/cell)),-np.inf)
    bake.rasterize_top(heights,vertices,faces)
    sections=[]
    for column in (9,19,20,33):
        samples=heights[:,column]
        water_height=.825
        cross=np.flatnonzero((samples[1:]>water_height)&(samples[:-1]<=water_height)&np.isfinite(samples[:-1]))
        sections.append(dict(east_m=west+(column+.5)*cell,
            submerged_samples=int(((samples<=water_height)&np.isfinite(samples)).sum()),
            missing_samples=int((~np.isfinite(samples)).sum()),
            wet_to_dry_north_intervals_m=[[north-(int(i)+1.5)*cell,north-(int(i)+.5)*cell] for i in cross]))
    return dict(source=path.relative_to(walk.ROOT).as_posix(),plane_m=.825,cell_m=cell,
        sections=sections,camera_test=dict(east_m=-593.,north_m=337.))


def coastline_boundaries():
    data=json.loads(walk.COAST.read_text(encoding='utf-8'))
    oahu,=[shape(item['geometry']) for item in data['features']
        if item['properties'].get('isle')=='Oahu' and item['properties'].get('water')==0]
    t=Transformer.from_crs(4326,6634,always_xy=True)
    x0,y0=t.transform(*json.loads((walk.ROOT/'config/aoi.json').read_text())['origin_lon_lat'])
    coast=translate(shapely.transform(oahu,t.transform,interleaved=False),xoff=-x0,yoff=-y0).boundary
    result={}
    for name,bounds in [('old',OLD),('trial',TRIAL),('bounded',BOUNDED)]:
        west,east,south,north=bounds
        sides={'west':[(west,south),(west,north)],'north':[(west,north),(east,north)]}
        result[name]={key:shapely.get_coordinates(coast.intersection(LineString(points))).tolist()
                      for key,points in sides.items()}
    return result


def room(points,bounds):
    east,north=np.asarray(points).T
    west_limit,east_limit,south_limit,north_limit=bounds
    return [float(x) for x in (east.min()-west_limit,east_limit-east.max(),
        north.min()-south_limit,north_limit-north.max())]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args=parser.parse_args()
    with ROUTE.open(newline='',encoding='utf-8-sig') as stream:
        checkpoint=[(float(row['east_m']),float(row['north_m'])) for row in csv.DictReader(stream)]
    before,after=room(checkpoint,OLD),room(checkpoint,TRIAL)
    wade_old,wade_new=room(WADING,OLD),room(WADING,TRIAL)
    coast=coastline_boundaries()
    if min(after)<TILE*2 or min(wade_new)<TILE or coast['trial']['north']:
        raise RuntimeError('The proposed rectangular water mesh does not bound the audited western reach')
    bounded=room(checkpoint,BOUNDED)
    if min(bounded)<TILE*5 or room(WADING,BOUNDED)[0]>=0.:
        raise RuntimeError('The bounded renderer trial must protect the dry route and retain far-water western wading')
    for bounds in (OLD,TRIAL,BOUNDED):
        if not all(value%TILE==0 for value in bounds):
            raise RuntimeError(f'Unaligned Water Zone tile edge: {bounds}')
    record=dict(old_bounds=OLD,trial_bounds=TRIAL,bounded_bounds=BOUNDED,tile_m=TILE,
        old_tile_counts=[round((OLD[1]-OLD[0])/TILE),round((OLD[3]-OLD[2])/TILE)],
        trial_tile_counts=[round((TRIAL[1]-TRIAL[0])/TILE),round((TRIAL[3]-TRIAL[2])/TILE)],
        bounded_tile_counts=[round((BOUNDED[1]-BOUNDED[0])/TILE),round((BOUNDED[3]-BOUNDED[2])/TILE)],
        route=dict(source=ROUTE.relative_to(walk.ROOT).as_posix(),sha256=sha(ROUTE),samples=len(checkpoint),
            old_clearance_m=before,trial_clearance_m=after,bounded_clearance_m=bounded),
        wading=dict(reference_points=WADING,old_clearance_m=wade_old,trial_clearance_m=wade_new),
        historical_shore_intersections=coast,terrain_section=terrain_section(),relocated_contact=relocated_contact(),
        limits='Distances are water rendering margins at audited camera-route and wading points. '
        'Historical shoreline intersections guide the scope but do not survey the art water edge or establish datum alignment. '
        'No new seabed heights or collision geometry are created.')
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(record,stream,indent=2)
        stream.write('\n')
    print(args.output)


if __name__=='__main__':
    main()
