"""Project northwest black pixels against the active meshes and local source cells."""

import argparse
import json
import re
import subprocess

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

from audit_m01_e410_offshore_source import local_surfaces, read_image, source_values, triangle_hits
from build_m01_e410_source_apron import ROOT, digest, vertical_z
from build_lanikai_shore_smooth_experiment import read_mesh


OUTPUT=ROOT/'reports/local/m01-northwest-black-shore'
PACKAGE=ROOT/'reports/local/m01-e410-submerged-bed-saved/motion-radeon'
FILL=ROOT/'reports/local/m01-e410-offshore-band/submerged-complete/submerged_bed.obj'
RAW_BED=ROOT/'data/raw/noaa_cudem_9428/kailua_bay_window.tif'
GUIDE=ROOT/'data/raw/noaa_ccap_2021/water/kailua_water_window.tif'
NOAA=ROOT/'data/raw/noaa_10335/tiles'
MODES=('baseline-7','baseline-20','baseline-33','coarse-off','background-off','bed-off',
       'apron-off','submerged-off','legacy-off','native-off','all-water-off','sun-shadow-off','stock-ocean','restored')
THRESHOLD=40.
ROI=(.058,.28,.32,.45)
STILL=.825


def mask(image):
    h,w=image.shape[:2]
    crop=np.zeros((h,w),dtype=bool)
    u,v,right,bottom=ROI
    crop[int(v*h):int(bottom*h),int(u*w):int(right*w)]=True
    return crop & ((image@np.array([.2126,.7152,.0722]))<THRESHOLD)


def camera_ray(u,v,ratio,heading,pitch,fov):
    yaw,rise=np.radians([heading,pitch])
    front=np.array([np.sin(yaw)*np.cos(rise),np.cos(yaw)*np.cos(rise),np.sin(rise)])
    right=np.array([np.cos(yaw),-np.sin(yaw),0.])
    up=np.array([-np.sin(yaw)*np.sin(rise),-np.cos(yaw)*np.sin(rise),np.cos(rise)])
    spread=np.tan(np.radians(fov/2.))
    return front+(2.*u-1.)*spread*right+(1.-2.*v)*ratio*spread*up


def components_for(source_mask):
    remaining={(int(x),int(y)) for y,x in np.argwhere(source_mask)}
    connected=[]
    while remaining:
        pending=[remaining.pop()]
        found=[]
        while pending:
            x,y=pending.pop()
            found.append((x,y))
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    neighbor=(x+dx,y+dy)
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        pending.append(neighbor)
        connected.append(np.array(found))
    result=[]
    for positions in sorted(connected,key=len,reverse=True)[:10]:
        if len(positions)<4:
            continue
        xs,ys=positions.T
        chosen={int(np.argmin(np.linalg.norm(positions-positions.mean(axis=0),axis=1))),int(np.argmin(xs)),
                int(np.argmax(xs)),int(np.argmin(ys)),int(np.argmax(ys))}
        result.append(dict(pixels=len(positions),sample_xy=positions[sorted(chosen)].tolist()))
    return result


def local_meshes():
    source=local_surfaces((-840.,230.,-365.,500.))
    source.pop('original_cudem_10m')
    xyz,faces=read_mesh(FILL)
    tris=xyz[faces]
    source['submerged']=(tris,shapely.STRtree(shapely.polygons(tris[:,:,:2])))
    return source


def local_noaa(positions,offset):
    hits=[[] for _ in positions]
    coords=np.asarray(positions)+offset
    for path in sorted(NOAA.glob('*.tif')):
        with rasterio.open(path) as raster:
            bound=raster.bounds
            ids=np.flatnonzero((coords[:,0]>=bound.left)&(coords[:,0]<bound.right)
                               &(coords[:,1]>=bound.bottom)&(coords[:,1]<bound.top))
            if not ids.size:
                continue
            sha=digest(path)
            for ident,value in zip(ids,raster.sample(coords[ids],masked=True)):
                z=None if np.ma.is_masked(value[0]) or not np.isfinite(value[0]) else float(value[0])
                hits[ident].append(dict(tile=path.name,z=z,sha256=sha))
    return hits


def audit(run,scene,packaged):
    if packaged:
        folder=OUTPUT/run
        folder.mkdir(exist_ok=True)
        source=PACKAGE/f'black-{scene}-candidate'
        rec=json.loads((source/'capture.json').read_text(encoding='utf-8'))['frames'][31]
        e,n,z,fov,yaw,pitch,_=rec['pose']
        pose=(e,n,z,(yaw+90.)%360.,pitch,fov)
        picture=read_image(source/rec['image'])
        modes={'packaged':picture}
    else:
        folder=OUTPUT/run
        pose=json.loads((folder/f'{scene}-baseline-20-pose.json').read_text(encoding='utf-8'))['camera']
        modes={mode:read_image(folder/f'{scene}-{mode}.png') for mode in MODES}
        picture=modes['baseline-20']
    h,w=picture.shape[:2]
    black=mask(picture)
    inventory=components_for(black)
    if not inventory:
        raise RuntimeError('Expected the reproduced dark wedges in the known region')
    origin=np.asarray(pose[:3])
    samples=[]
    meshes=local_meshes()
    for i,group in enumerate(inventory):
        for x,y in group['sample_xy']:
            uv=[(x+.5)/w,(y+.5)/h]
            d=camera_ray(*uv,h/w,*pose[3:])
            water=origin+d*(STILL-origin[2])/d[2]
            if d[2]>=0. or np.linalg.norm(water-origin)>350.:
                continue
            d=d/np.linalg.norm(d)
            hits={}
            below={}
            for name,(tris,index) in meshes.items():
                hits[name]=triangle_hits(tris,origin,d,maximum=350.)
                ids=index.query(shapely.Point(water[:2]),predicate='intersects')
                below[name]=max((vertical_z(tris[j],water[:2]) for j in ids),default=None)
            samples.append(dict(group=i,pixel=[x,y],uv=uv,water_plane=water.tolist(),ray_hits=hits,
                               vertical_z=below,colors={key:image[y,x,:3].tolist() for key,image in modes.items()}))
    water_positions=np.array([row['water_plane'][:2] for row in samples])
    lonlat=json.loads((ROOT/'config/aoi.json').read_text(encoding='utf-8'))['origin_lon_lat']
    offset=np.array(Transformer.from_crs(4326,6634,always_xy=True).transform(*lonlat))
    raw_bed=source_values(RAW_BED,water_positions,offset)
    noaa=local_noaa(water_positions,offset)
    guide=source_values(GUIDE,water_positions,offset)
    for row,bed,dem,wet in zip(samples,raw_bed,noaa,guide):
        row.update(cudem_cell_m=bed,noaa_cells=dem,water_guide=wet)
    statistics={key:dict(pixels=int(mask(image).sum()),persistent_pixels=int((black&mask(image)).sum()))
                for key,image in modes.items()}
    out=folder/f'{scene}-black-source.json'
    with out.open('x',encoding='utf-8') as stream:
        json.dump(dict(camera=pose,dimensions=[w,h],phase_controls=statistics,components=inventory,samples=samples,
                       source_datums='CUDEM local MSL and NOAA NAVD88 without a verified vertical conversion.',
                       limitations='Unrefracted limited-length rays with 0.825 m still-water reference. '
                                   'Nearest source cells and 2021 water guide are approximate coverage indicators.'),stream,indent=2)
    print(scene,'projected',len(samples),'near-black source samples',statistics,flush=True)


def measure_trial(run):
    folder=OUTPUT/run
    evidence=json.loads((folder/'complete.json').read_text(encoding='utf-8'))['results']
    results={}
    for scene,record in evidence.items():
        site=f'{scene}-reported'
        fixed={}
        for phase,pair in record['views'][site].items():
            first,second=(read_image(folder/pair[k]['frame']['image']) for k in ('baseline','candidate'))
            before,after=mask(first),mask(second)
            fixed[phase]=dict(baseline=int(before.sum()),candidate=int(after.sum()),matching=int((before&after).sum()))
        live={}
        for mode in ('baseline','candidate'):
            directory=folder/f'{site}-{mode}'
            record_path=folder/f'{site}-{mode}.json'
            record=json.loads(record_path.read_text(encoding='utf-8'))
            target=directory/'%04d.png'
            w,h=record['frames'][0]['dimensions_px']
            command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(target),
                     '-f','rawvideo','-pix_fmt','rgb24','-']
            counts=[]
            with subprocess.Popen(command,stdout=subprocess.PIPE) as capture:
                for _ in record['frames']:
                    data=capture.stdout.read(w*h*3)
                    if len(data)!=w*h*3:
                        raise RuntimeError('A recorded PNG series ended early')
                    pixels=np.frombuffer(data,dtype=np.uint8).reshape(h,w,3)
                    counts.append(int(mask(pixels).sum()))
                if capture.stdout.read(1) or capture.wait(timeout=10):
                    raise RuntimeError('Unexpected clip length or decode state')
            live[mode]=dict(counts=counts,frame_count=record['frame_count'],window_s=record['sampled_seconds'],
                            maximum_gap_s=record['max_frame_gap_s'],maximum_black=max(counts),
                            positive_frames=sum(y>0 for y in counts))
        results[scene]=dict(fixed=fixed,live=live)
    with (folder/'measured.json').open('x',encoding='utf-8') as stream:
        json.dump(dict(roi=ROI,threshold=THRESHOLD,results=results),stream,indent=2)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--scene',choices=('day','morning'))
    parser.add_argument('--packaged',action='store_true')
    parser.add_argument('--metrics',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a local report label')
    if args.metrics:
        measure_trial(args.run)
    elif args.scene:
        audit(args.run,args.scene,args.packaged)
    else:
        parser.error('Choose a scene or the complete trial metrics')
