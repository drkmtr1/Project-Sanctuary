"""Compare fixed-view offshore pixels with source heights and exact mesh intersections."""

import argparse
import json
import re
import sys

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

from build_m01_e410_source_apron import BED, COARSE, DEM, ROOT, digest, vertical_z
from build_lanikai_shore_smooth_experiment import read_mesh

sys.path.insert(0,str(ROOT/'scripts'))
from check_m01_dry_wedge_lighting import read_image


OUTPUT = ROOT/'reports/local/m01-e410-offshore-band'
RAW_BED = ROOT/'data/raw/noaa_cudem_9428/kailua_bay_window.tif'
APRON = ROOT/'reports/local/m01-e410-water-corner/source-apron-verified/restored_shore_apron.obj'
BACKGROUND = ROOT/'data/derived/noaa_10335_lanikai_cutout_experiment/aoi_10m.obj'
ORIGINAL_BED = ROOT/'data/derived/noaa_cudem_9428/bay_seabed_10m.obj'
MESHES = {'coarse':COARSE,'cudem':BED,'apron':APRON,'background':BACKGROUND,'original_cudem_10m':ORIGINAL_BED}
CONTROL_NAMES = ('baseline','bed-off','legacy-off','apron-off','native-off','stock-water','restored')
PIXELS = [(u, v) for u in (.008,.03,.06,.10,.14,.18,.22,.26,.30,.38,.48)
          for v in (.48,.52,.55,.58,.61,.64,.67,.70,.73,.76)]


def local_surfaces(bounds=(-421.,242.,-340.,335.)):
    result = {}
    lo,hi = np.asarray(bounds).reshape(2,2)
    for name,path in MESHES.items():
        points,faces = read_mesh(path)
        tris = points[faces]
        tris = tris[((tris[:,:,:2].max(axis=1)>lo)&(tris[:,:,:2].min(axis=1)<hi)).all(axis=1)]
        xy = shapely.polygons(tris[:,:,:2])
        result[name] = (tris,shapely.STRtree(xy))
    return result


def triangle_hits(triangles, origin, direction, maximum=90.):
    a,b,c = triangles.transpose(1,0,2)
    u,v = b-a,c-a
    p = np.cross(direction,v)
    det = (u*p).sum(axis=1)
    nonzero = np.abs(det)>1e-9
    safe = np.where(nonzero,det,1.)
    delta = origin-a
    bary_u = (delta*p).sum(axis=1)/safe
    q = np.cross(delta,u)
    bary_v = (direction*q).sum(axis=1)/safe
    dist = (v*q).sum(axis=1)/safe
    valid = nonzero&(dist>0.)&(dist<maximum)&(bary_u>=-1e-7)&(bary_v>=-1e-7)&(bary_u+bary_v<=1.+1e-7)
    distances = dist[valid]
    return None if not distances.size else (origin+distances.min()*direction).round(5).tolist()


def source_values(path, positions, offset):
    with rasterio.open(path) as raster:
        transformer = Transformer.from_crs(6634,raster.crs,always_xy=True)
        east,north = transformer.transform(*(positions+offset).T)
        values = raster.sample(zip(east,north),masked=True)
        return [None if np.ma.is_masked(value[0]) or not np.isfinite(value[0]) else float(value[0]) for value in values]


def local_color(picture, uv):
    h,w = picture.shape[:2]
    x,y = (int(uv[0]*w),int(uv[1]*h))
    pixels = picture[max(0,y-3):y+4,max(0,x-3):x+4,:3]
    return np.median(pixels.reshape(-1,3),axis=0).tolist()


def packaged_projection(scene):
    folder = ROOT/f'reports/local/m01-e410-source-apron-saved/motion-radeon/corner-{scene}-candidate'
    capture = json.loads((folder/'capture.json').read_text(encoding='utf-8'))['frames'][30]
    picture = read_image(folder/capture['image'])
    h,w = picture.shape[:2]
    east,north,z,fov,yaw,pitch,_ = capture['pose']
    origin = np.array([east,north,z])
    heading,rise = np.radians([yaw+90.,pitch])
    front = np.array([np.sin(heading)*np.cos(rise),np.cos(heading)*np.cos(rise),np.sin(rise)])
    right = np.array([np.cos(heading),-np.sin(heading),0.])
    up = np.array([-np.sin(heading)*np.sin(rise),-np.cos(heading)*np.sin(rise),np.cos(rise)])
    spread = np.tan(np.radians(fov/2.))
    rows = []
    for u,v in PIXELS:
        direction = front+(2.*u-1.)*spread*right+(1.-2.*v)*spread*h/w*up
        if direction[2]<0.:
            point = origin+direction*(.825-origin[2])/direction[2]
            rows.append(dict(uv=[u,v],water_plane=point.tolist(),hits=[]))
    return rows,capture['pose'],(w,h),{'packaged':picture}


def controlled_projection(folder,scene):
    opened = json.loads((folder/f'{scene}-pixel-rays.json').read_text(encoding='utf-8'))
    records = [ray for ray in opened['rays'] if ray['water_plane']]
    view = json.loads((folder/f'{scene}-baseline-pose.json').read_text(encoding='utf-8'))
    images = {name:read_image(folder/f'{scene}-{name}.png') for name in CONTROL_NAMES}
    return records,view['camera'],tuple(opened['viewport']),images


def audit(run,scene,packaged=False):
    folder = OUTPUT/run
    if packaged:
        folder.mkdir(exist_ok=True)
        records,pose,expected_size,images = packaged_projection(scene)
    else:
        records,pose,expected_size,images = controlled_projection(folder,scene)
    camera = np.array(pose[:3])
    water = np.array([ray['water_plane'] for ray in records])
    origin = json.loads((ROOT/'config/aoi.json').read_text(encoding='utf-8'))['origin_lon_lat']
    offset = np.array(Transformer.from_crs(4326,6634,always_xy=True).transform(*origin))
    raw = {name:source_values(path,water[:,:2],offset) for name,path in [('NOAA',DEM),('CUDEM',RAW_BED)]}
    for name,picture in images.items():
        if max(abs(a-b) for a,b in zip(picture.shape[1::-1],expected_size))>1:
            raise RuntimeError(f'The rendered {name} and pixel ray sizes disagree')
    surfaces = local_surfaces()
    rows = []
    for i,ray in enumerate(records):
        pos = water[i]
        vector = pos-camera
        direction = vector/np.linalg.norm(vector)
        sampled = {}
        intersections = {}
        for key,(tris,tree) in surfaces.items():
            ids = tree.query(shapely.Point(pos[:2]),predicate='intersects')
            sampled[key] = max((vertical_z(tris[idx],pos[:2]) for idx in ids),default=None)
            intersections[key] = triangle_hits(tris,camera,direction)
        rows.append(dict(uv=ray['uv'],water_plane=pos.tolist(),native_collision_rays=ray['hits'],
                         vertical_mesh_z=sampled,mesh_ray_hits=intersections,
                         tile_cell_z={name:values[i] for name,values in raw.items()},
                         median_RGB={name:local_color(image,ray['uv']) for name,image in images.items()}))
    with (folder/f'{scene}-source-projection.json').open('x',encoding='utf-8') as stream:
        json.dump(dict(camera=pose,viewport=expected_size,rendered_dimensions=next(iter(images.values())).shape[1::-1],rows=rows,
                       data_sha256={path.relative_to(ROOT).as_posix():digest(path)
                                    for path in (*MESHES.values(),DEM,RAW_BED)},
                       limits='Straight, unrefracted rays with a 90 m limit and a flat 0.825 m reference plane. '
                              'Local NOAA and CUDEM sampling preserves source no-data and original vertical datums.'),stream,indent=2)
    print(scene,len(rows),'screen rays compared against source and mesh heights',flush=True)


def trial_metrics(run):
    folder = OUTPUT/run
    complete = json.loads((folder/'complete.json').read_text(encoding='utf-8'))
    source = json.loads((OUTPUT/'packaged-with-original/day-source-projection.json').read_text(encoding='utf-8'))
    dark = [row['uv'] for row in source['rows'] if row['uv'][0]<.23 and .57<=row['uv'][1]<=.73
            and row['median_RGB']['packaged'][1]<105]
    if len(dark)!=9:
        raise RuntimeError('The original nine dark-band sample positions changed')
    luma = np.array([.2126,.7152,.0722])
    result = {'fixed_corner_sample_luma':{},'live_shoreline_sample_scan':{},
              'scope':'Seven evenly spaced source frames per live sequence. ROI x 0–56%, y 46–78%. '
                      'Near-black means Rec. 709 luma below 22 in 8-bit output. Tradeoffs at the edge also require visual review.'}
    for site,shots in complete['results'].items():
        if site.endswith('corner'):
            result['fixed_corner_sample_luma'][site] = {}
            for phase,variants in shots.items():
                medians = {}
                for variant,data in variants.items():
                    picture = read_image(folder/data['frame']['image'])
                    medians[variant] = float(np.median([local_color(picture,uv)@luma for uv in dark]))
                result['fixed_corner_sample_luma'][site][phase] = medians
        if not site.endswith(('corner','natural-west')):
            continue
        for variant in ('baseline','candidate'):
            key = f'{site}-{variant}'
            records = json.loads((folder/f'{key}.json').read_text(encoding='utf-8'))
            selected = np.linspace(0,records['frame_count']-1,7,dtype=int)
            scans = {}
            for frame in selected:
                name = records['frames'][frame]['image']
                image = read_image(folder/key/name)
                height,width = image.shape[:2]
                shore = image[int(.46*height):int(.78*height),:int(.56*width),:]
                scans[name] = int((shore@luma<22.).sum())
            result['live_shoreline_sample_scan'][key] = dict(frame_count=records['frame_count'],
                sampled_seconds=records['sampled_seconds'],max_frame_gap_s=records['max_frame_gap_s'],near_black_by_sample=scans)
    with (folder/'measured.json').open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--scene',choices=('day','morning'))
    parser.add_argument('--packaged',action='store_true')
    parser.add_argument('--metrics',action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use the existing simple render label')
    if args.metrics:
        trial_metrics(args.run)
    elif args.scene:
        audit(args.run,args.scene,args.packaged)
    else:
        parser.error('Choose a scene or analyze the paired trial metrics')
