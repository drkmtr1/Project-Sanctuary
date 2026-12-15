"""Restore only locally measured nearshore terrain omitted by the coarse cutout."""

import argparse
from collections import Counter, defaultdict, deque
import hashlib
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import rasterio
import shapely

from build_lanikai_shore_smooth_experiment import read_mesh


ROOT = Path(__file__).resolve().parents[1]
COARSE = ROOT / 'data/derived/noaa_e760_open_shore_continuous_trial_coupled/coast_5m_cutout.obj'
BED = ROOT / 'data/derived/noaa_e1045_inland_coverage_trial_paired_closure/retained_bed.obj'
DEM = ROOT / 'data/raw/noaa_10335/tiles/4QFJ315665.tif'
OUTPUT = ROOT / 'reports/local/m01-e410-water-corner/source-apron-verified'
SEARCH = (-463.9, 241.89, -343.9, 321.89)
PATCH_WEST = -406.9
STEP = .5
LOWEST_WATER_M = .825 - .09625


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def local_triangles(path):
    points, faces = read_mesh(path)
    lo, hi = np.asarray(SEARCH).reshape(2,2)
    polys = points[faces]
    overlap = ((polys[:,:,:2].max(axis=1)>lo) & (polys[:,:,:2].min(axis=1)<hi)).all(axis=1)
    return polys[overlap]


def vertical_z(triangle, xy):
    a,b,c=triangle
    coefficients=np.linalg.solve(np.column_stack((b[:2]-a[:2],c[:2]-a[:2])),xy-a[:2])
    return float(a[2]+coefficients @ [b[2]-a[2],c[2]-a[2]])


def inputs(coarse):
    lo, hi = np.asarray(SEARCH).reshape(2,2)
    e,n=np.meshgrid(*[np.round(np.arange(a,b+STEP/2.,STEP),3) for a,b in zip(lo,hi)])
    xy=np.column_stack((e.ravel(),n.ravel()))
    origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
    offset=np.array(Transformer.from_crs(4326,6634,always_xy=True).transform(*origin))
    with rasterio.open(DEM) as tile:
        if tile.res!=(STEP,STEP) or tile.nodata!=-999999.:
            raise RuntimeError('The exact NOAA pixel grid is required')
        z=np.array([np.nan if np.ma.is_masked(v[0]) else float(v[0]) for v in tile.sample(xy+offset,masked=True)])
    ids=np.arange(len(xy)).reshape(e.shape)
    a,b,c,d=(ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1])
    src=np.concatenate((np.stack((a,b,c),axis=-1).reshape(-1,3),np.stack((a,c,d),axis=-1).reshape(-1,3)))
    src=src[np.isfinite(z[src]).all(axis=1)]
    old=shapely.polygons(coarse[:,:,:2])
    land=shapely.union_all(old)
    overlap=shapely.area(shapely.intersection(shapely.polygons(xy[src]),land))
    if np.any((overlap>1e-6)&(overlap<STEP*STEP/2.-1e-6)):
        raise RuntimeError('The raw lattice crosses a coarse boundary inside a triangle')
    return xy,z,src[overlap<1e-7],land,old


def component(faces,xy):
    edges=defaultdict(list)
    for i,(a,b,c) in enumerate(faces):
        for u,v in ((a,b),(b,c),(c,a)):
            edges[tuple(sorted((u,v)))].append(i)
    distances=np.linalg.norm(xy[faces].mean(axis=1)-[-402.75,267.60],axis=1)
    start=int(np.argmin(distances))
    if distances[start]>.55:
        raise RuntimeError('The omitted source does not cover the reported corner')
    pending=deque([start])
    visited={start}
    while pending:
        a,b,c=faces[pending.popleft()]
        for u,v in ((a,b),(b,c),(c,a)):
            for adjacent in edges[tuple(sorted((u,v)))]:
                if adjacent not in visited:
                    visited.add(adjacent)
                    pending.append(adjacent)
    return faces[sorted(visited)]


def audit_surface(xy,z,faces,coarse,land,old,bed):
    ids=np.unique(faces)
    edges=Counter(tuple(sorted(pair)) for a,b,c in faces for pair in ((a,b),(b,c),(c,a)))
    rim=np.array([pair for pair,count in edges.items() if count==1])
    segments=shapely.linestrings(xy[rim])
    matched=shapely.length(shapely.intersection(segments,land.boundary))>.499
    pinned=np.unique(rim[matched])
    if not len(pinned):
        raise RuntimeError('The replacement does not share the coarse edge')
    old_index=shapely.STRtree(old)
    original=z[pinned].copy()
    for v in pinned:
        refs=old_index.query(shapely.Point(xy[v]).buffer(.00005),predicate='intersects')
        heights=[vertical_z(coarse[ref],xy[v]) for ref in refs]
        if not heights or max(heights)-min(heights)>.001:
            raise RuntimeError('Conflicting original elevation at a shared edge')
        z[v]=heights[0]
    max_edit=float(np.max(abs(z[pinned]-original)))
    heights,shape=z[faces],xy[faces]
    gradient=np.linalg.solve(shape[:,1:]-shape[:,:1],(heights[:,1:]-heights[:,:1])[...,None])[...,0]
    grade=float(np.max(np.linalg.norm(gradient,axis=1)))
    separation=[]
    bed_index=shapely.STRtree(shapely.polygons(bed[:,:,:2]))
    for pos,revised in zip(shape.mean(axis=1),heights.mean(axis=1)):
        for idx in bed_index.query(shapely.Point(pos),predicate='intersects'):
            separation.append(float(revised-vertical_z(bed[idx],pos)))
    free=rim[~matched]
    visible=free[z[free].max(axis=1)>LOWEST_WATER_M-.025]
    result=dict(vertices=len(ids),triangles=len(faces),fixed_edge_vertices=len(pinned),
                fixed_height_source_disagreement_m=max_edit,max_grade=grade,bed_overlap_centroids=len(separation),
                bed_min_separation_m=min(separation) if separation else None,
                other_boundary_edges=len(free),potential_exposed_boundary_edges=len(visible),
                potentially_exposed_bounds=(xy[visible].min(axis=(0,1)).tolist()+xy[visible].max(axis=(0,1)).tolist()) if len(visible) else [],
                bounds=xy[ids].min(axis=0).tolist()+xy[ids].max(axis=0).tolist())
    return ids,result


def run(output):
    coarse,bed=local_triangles(COARSE),local_triangles(BED)
    xy,z,candidates,land,old=inputs(coarse)
    # The western no-data rim contains elevations that can emerge through the
    # waves. Bound this repair where the old coast edge is already submerged.
    faces=component(candidates[(xy[candidates,0]>=PATCH_WEST).all(axis=1)],xy)
    ids,result=audit_surface(xy,z,faces,coarse,land,old,bed)
    output.mkdir()
    descriptor=dict(sources={p.relative_to(ROOT).as_posix():digest(p) for p in (COARSE,BED,DEM)},
                    audit=result,search=SEARCH,imposed_west_boundary_m=PATCH_WEST,minimum_art_water_m=LOWEST_WATER_M)
    (output/'audit.json').write_text(json.dumps(descriptor,indent=2)+'\n',encoding='utf-8')
    print(result,flush=True)
    overlap=result['bed_min_separation_m']
    if (result['fixed_height_source_disagreement_m']>.18 or result['max_grade']>.46
            or (overlap is not None and overlap<.06) or result['potential_exposed_boundary_edges']):
        raise RuntimeError('One or more source, fixed edge, bed overlap or exposed boundary conditions failed')
    index={vertex:i for i,vertex in enumerate(ids,1)}
    with (output/'restored_shore_apron.obj').open('x',encoding='ascii') as f:
        for i in ids:
            f.write(f'v {xy[i,0]:.5f} {xy[i,1]:.5f} {z[i]:.5f}\n')
        for a,b,c in faces:
            f.write(f'f {index[a]} {index[b]} {index[c]}\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    run(parser.parse_args().output)
