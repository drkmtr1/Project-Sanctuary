"""Test a finite negative-CUDEM patch beneath the diagnosed E410 water band."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

from audit_m01_e410_offshore_source import OUTPUT, RAW_BED, ROOT, digest, local_surfaces, triangle_hits
from build_m01_e410_source_apron import vertical_z


FOLDER = OUTPUT/'submerged-bed'
BOUNDS = (-424.,262.,-381.,290.)
SURVEY_BOUNDS = (-520.,244.,-376.,324.)
STEP = 1.
RENDER_WATER_TROUGH = .825-.09625


def sampler():
    origin = json.loads((ROOT/'config/aoi.json').read_text(encoding='utf-8'))['origin_lon_lat']
    offset = np.array(Transformer.from_crs(4326,6634,always_xy=True).transform(*origin))
    with rasterio.open(RAW_BED) as raw:
        data = raw.read(1)
        inverse = ~raw.transform
        transform = Transformer.from_crs(6634,raw.crs,always_xy=True)
        nodata = raw.nodata

    def sample(positions):
        col,row = inverse*transform.transform(*(np.asarray(positions)+offset).T)
        col,row = col-.5,row-.5
        i,j = np.floor(row).astype(int),np.floor(col).astype(int)
        if np.any((i<0)|(j<0)|(i>=data.shape[0]-1)|(j>=data.shape[1]-1)):
            raise RuntimeError('Patch extends beyond the retained bathymetry raster')
        source = np.column_stack((data[i,j],data[i,j+1],data[i+1,j],data[i+1,j+1]))
        u,v = col-j,row-i
        weight = np.column_stack(((1-u)*(1-v),u*(1-v),(1-u)*v,u*v))
        valid = ((source!=nodata)&np.isfinite(source)&(source<0.)).all(axis=1)
        return np.where(valid,(source*weight).sum(axis=1),np.nan)

    return sample


def dark_rays():
    path = OUTPUT/'packaged-with-original/day-source-projection.json'
    record = json.loads(path.read_text(encoding='utf-8'))
    candidates = []
    for row in record['rows']:
        u,v=row['uv']
        if u<.23 and .57<=v<=.73 and row['median_RGB']['packaged'][1]<105:
            if any(row['mesh_ray_hits'].values()) or row['tile_cell_z']['CUDEM'] is None:
                raise RuntimeError('The diagnosed dark samples or source identity changed')
            candidates.append(row)
    if len(candidates)!=9:
        raise RuntimeError('Expected the nine independently diagnosed dark-band rays')
    return np.array(record['camera'][:3]),candidates


def shapes_of(triangles):
    return shapely.polygons(triangles[:,:,:2])


def supported_target(source,old,bounds,camera,rays):
    west,south,east,north = bounds
    x,y = np.meshgrid(np.arange(west,east+STEP,STEP),np.arange(south,north+STEP,STEP))
    ground = source(np.column_stack((x.ravel(),y.ravel()))).reshape(x.shape)
    finite = np.isfinite(ground)
    row,col = np.where(finite[:-1,:-1]&finite[:-1,1:]&finite[1:,:-1]&finite[1:,1:])
    cells = shapely.box(x[row,col],y[row,col],x[row,col]+STEP,y[row,col]+STEP)
    missing = shapely.difference(cells,old)
    seeds = np.array([ray['water_plane'] for ray in rays])
    seeds += (seeds-camera)*((-.4-seeds[:,2])/(seeds[:,2]-camera[2]))[:,None]
    components = shapely.get_parts(shapely.union_all(missing))
    target = [p for p in components if p.geom_type=='Polygon' and p.distance(shapely.MultiPoint(seeds[:,:2]))<.5]
    if len(target)!=1:
        raise RuntimeError(f'Expected one finite source-supported shoreward strip, got {len(target)}')
    return target[0],missing


def survey():
    bounds = SURVEY_BOUNDS
    surfaces = local_surfaces(bounds)
    old = shapely.union_all(shapes_of(surfaces['cudem'][0]))
    camera,rays = dark_rays()
    footprint,_ = supported_target(sampler(),old,bounds,camera,rays)
    rim = footprint.boundary.difference(old.buffer(1e-5))
    outer = shapely.box(*bounds)
    result = dict(search_bounds=bounds,connected_supported_footprint_bounds=footprint.bounds,
                  connected_supported_area_m2=footprint.area,open_rim_m=rim.length,
                  open_rim_on_search_edges_m=rim.intersection(outer.boundary.buffer(1e-5)).length,
                  scope='Expanded numerical survey only. A search-edge opening is unresolved, and source validity is not visual authorization.')
    with (OUTPUT/'extended-source-survey.json').open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps(result,indent=2),flush=True)


def build(folder,complete=False):
    bounds = SURVEY_BOUNDS if complete else BOUNDS
    source = sampler()
    surfaces = local_surfaces(bounds)
    bed,bed_tree = surfaces['cudem']
    old = shapely.union_all(shapes_of(bed))
    outer = shapely.box(*bounds)
    camera,rays = dark_rays()
    footprint,missing = supported_target(source,old,bounds,camera,rays)
    if footprint.area>500.:
        raise RuntimeError(f'The source-supported component exceeds this local trial: {footprint.area:.2f} m²')

    pieces = shapely.get_parts(shapely.intersection(missing,footprint))
    pieces = [p for p in pieces if p.geom_type=='Polygon' and p.area>1e-9]
    triangles = shapely.get_parts(shapely.constrained_delaunay_triangles(pieces))
    xy = np.array([np.asarray(poly.exterior.coords)[:3] for poly in triangles if poly.area>1e-9])
    points,faces = np.unique(np.round(xy.reshape(-1,2),8),return_inverse=True,axis=0)
    faces = faces.reshape(-1,3)
    z = source(points)
    if not np.isfinite(z).all():
        raise RuntimeError('A patch vertex lies outside strictly negative, measured source cells')

    pinned = []
    heights = z.copy()
    for i,point in enumerate(points):
        nearby = bed_tree.query(shapely.Point(point).buffer(1e-6),predicate='intersects')
        if len(nearby):
            values = [vertical_z(bed[idx],point) for idx in nearby]
            if max(values)-min(values)>1e-5:
                raise RuntimeError(f'Incompatible retained heights at {point}: {values}')
            heights[i] = values[0]
            pinned.append(i)
    displacement = float(np.abs(z-heights).max())
    if not pinned or displacement>.30 or heights.max()>=0.:
        raise RuntimeError(f'Unsupported seam pin: {len(pinned)} pins, {displacement:.3f} m change, peak {heights.max():.3f} m')
    vertices = np.column_stack((points,heights))
    t = vertices[faces]
    norm = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    if np.any(np.abs(norm[:,2])<1e-9):
        raise RuntimeError('The resulting submerged faces include a degenerate triangle')
    faces[norm[:,2]<0] = faces[norm[:,2]<0,::-1]
    grade = float((np.linalg.norm(norm[:,:2],axis=1)/np.abs(norm[:,2])).max())
    if grade>.45:
        raise RuntimeError(f'The retained join creates a {grade:.2%} grade')
    t = vertices[faces]
    poly = shapes_of(t)
    union = shapely.union_all(poly)
    if (union.symmetric_difference(footprint).area>1e-5 or union.intersection(old).area>1e-6
            or abs(shapely.area(poly).sum()-union.area)>1e-6):
        raise RuntimeError('The submerged patch overlaps retained bed or is topologically incomplete')

    minimum = {}
    for label in ('coarse','apron','background'):
        other,index = surfaces[label]
        gaps = []
        for i,query in enumerate(poly):
            for j in index.query(query,predicate='intersects'):
                section = query.intersection(shapely.Polygon(other[j,:,:2]))
                if section.area>1e-10:
                    for a in shapely.get_coordinates(section):
                        gaps.append(vertical_z(other[j],a)-vertical_z(t[i],a))
        if gaps and min(gaps)<.32:
            raise RuntimeError(f'New surface could protrude through {label}: {min(gaps):.3f} m')
        minimum[label] = min(gaps,default=None)

    counts = Counter(tuple(sorted((a,b))) for face in faces for a,b in zip(face,np.roll(face,-1)))
    rim = shapely.MultiLineString([points[np.array(pair)] for pair,count in counts.items() if count==1])
    open_rim = rim.difference(old.buffer(1e-5))
    cutoff = open_rim.intersection(outer.boundary.buffer(1e-5)).length
    if cutoff>(1e-5 if complete else 25.):
        raise RuntimeError(f'Potentially artificial submerged boundary is too long ({cutoff:.2f} m)')
    ray_hits = []
    for row in rays:
        vector = np.array(row['water_plane'])-camera
        hit = triangle_hits(t,camera,vector/np.linalg.norm(vector))
        ray_hits.append(dict(uv=row['uv'],intersection=hit))
    if any(row['intersection'] is None for row in ray_hits):
        raise RuntimeError(f'A diagnosed dark ray remains unsupported: {ray_hits}')

    folder.mkdir()
    mesh = folder/'submerged_bed.obj'
    with mesh.open('x',encoding='ascii') as stream:
        stream.write('# Local E/N/Z in meters, strictly negative measured CUDEM and retained joins.\n')
        np.savetxt(stream,vertices,fmt='v %.8f %.8f %.8f')
        np.savetxt(stream,faces+1,fmt='f %d %d %d')
    record = dict(source=str(Path(RAW_BED).relative_to(ROOT)),source_sha256=digest(RAW_BED),
                  minimum_depth_below_wave_trough_m=RENDER_WATER_TROUGH-float(heights.max()),
                  fixed_vertex_count=len(pinned),maximum_pin_change_m=displacement,max_grade=grade,
                  vertices=len(vertices),faces=len(faces),area_m2=union.area,bounds=union.bounds,
                  separation_beneath_existing_geometry_m=minimum,open_rim_m=open_rim.length,
                  rim_at_trial_box_m=cutoff,render_triangle_ray_hits=ray_hits,
                  limits='Render-only local MSL approximation. Unjoined underwater edges remain open. '
                         'No NAVD88 conversion, extrapolation, change to old bed or inferred walkable ocean.')
    with (folder/'audit.json').open('x',encoding='utf-8') as stream:
        json.dump(record,stream,indent=2)
    print(json.dumps(record,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default=FOLDER.name)
    parser.add_argument('--survey',action='store_true')
    parser.add_argument('--complete',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a new local report label')
    if args.survey:
        survey()
    else:
        build(OUTPUT/args.run,args.complete)
