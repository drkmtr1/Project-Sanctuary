"""Survey full finite-source shoreline components seen in the northwest black wedges."""

import argparse
from collections import Counter
import json

import numpy as np
import shapely

from audit_m01_northwest_black_shore import OUTPUT, camera_ray, local_meshes, triangle_hits
from build_e1045_inland_coverage_trial import face_grades, read_native_source
from build_lanikai_shore_smooth_experiment import read_mesh
from build_m01_e410_source_apron import vertical_z


SEARCH=(-790.,210.,-375.,415.)
LAND=('coarse','background','apron')
TOLERANCE=1e-6
TROUGH=.825-.09625
FREE_EDGE_TARGET=TROUGH-.026
TAPER_M=.75


def native_grid(heights, complete, transform):
    r,c=np.nonzero(complete)
    rr=np.column_stack((r,r,r+1,r+1))
    cc=np.column_stack((c,c+1,c+1,c))
    e,n=transform*(cc,rr)
    xyz=np.stack((e,n,heights[rr,cc]),axis=2)
    return np.concatenate((xyz[:,[0,1,2],:],xyz[:,[0,2,3],:]),axis=0)


def components_data():
    heights,complete,transform,support,data = read_native_source(SEARCH)
    xyz=native_grid(heights,complete,transform)
    meshes=local_meshes()
    occupied=shapely.union_all([shapely.union_all(shapely.polygons(meshes[key][0][:,:,:2])) for key in LAND],grid_size=TOLERANCE)
    parts=[p for p in shapely.get_parts(shapely.difference(support,occupied,grid_size=TOLERANCE)) if p.geom_type=='Polygon']
    candidates={}
    rows=[]
    for scene in ('day','morning'):
        record=json.loads((OUTPUT/'packaged'/f'{scene}-black-source.json').read_text(encoding='utf-8'))
        eye=np.array(record['camera'][:3])
        for sample in record['samples']:
            measured=np.array(sample['water_plane'])
            direction=measured-eye
            normalized=direction/np.linalg.norm(direction)
            hit=triangle_hits(xyz,eye,normalized,maximum=290.)
            matched=[]
            if hit is not None:
                p=shapely.Point(hit[:2])
                matched=[i for i,x in enumerate(parts) if x.distance(p)<=.00005]
                for i in matched:
                    candidates.setdefault(i,[]).append(dict(scene=scene,group=sample['group'],pixel=sample['pixel'],source_hit=hit))
            rows.append(dict(scene=scene,group=sample['group'],pixel=sample['pixel'],source_hit=hit,
                             components=matched,water_plane=sample['water_plane']))
    return data,xyz,occupied,support,parts,candidates,rows


def survey():
    data,_,occupied,support,parts,candidates,rows=components_data()
    window=shapely.box(*SEARCH)
    found=[]
    for idx,matched in sorted(candidates.items()):
        poly=parts[idx]
        found.append(dict(index=idx,area_m2=poly.area,bounds=poly.bounds,perimeter_m=poly.length,
                          retained_land_contact_m=poly.boundary.intersection(occupied.boundary.buffer(TOLERANCE)).length,
                          finite_source_contact_m=poly.boundary.intersection(support.boundary.buffer(TOLERANCE)).length,
                          imposed_window_contact_m=poly.boundary.intersection(window.boundary.buffer(TOLERANCE)).length,
                          groups=sorted({r['group'] for r in matched}),matched_samples=matched))
    result=dict(search=SEARCH,source=data,components=found,screen_samples=rows)
    with (OUTPUT/'supported-components.json').open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps([{key:value for key,value in comp.items() if key!='matched_samples'} for comp in found],indent=2),flush=True)
    print(len(rows),'rays,',sum(row['source_hit'] is not None for row in rows),'hit raw NOAA,',
          sum(bool(row['components']) for row in rows),'hit traced missing components',flush=True)


def clip_source(xyz,footprint):
    low,high=np.asarray(footprint.bounds).reshape(2,2)
    mask=((xyz[:,:,:2].min(axis=1)<high)&(xyz[:,:,:2].max(axis=1)>low)).all(axis=1)
    xyz=xyz[mask]
    polygons=shapely.polygons(xyz[:,:,:2])
    selected=np.flatnonzero(shapely.intersects(polygons,footprint))
    triangles=[]
    for i in selected:
        clip=polygons[i].intersection(footprint)
        for poly in shapely.get_parts(clip):
            if poly.geom_type!='Polygon' or poly.area<1e-9:
                continue
            for tri in shapely.constrained_delaunay_triangles(poly).geoms:
                points=np.asarray(tri.exterior.coords)[:3]
                triangles.append(np.column_stack((points,[vertical_z(xyz[i],p) for p in points])))
    content=np.asarray(triangles)
    local=content.reshape(-1,3)
    points,first,ids=np.unique(np.round(local[:,:2],7),return_index=True,return_inverse=True,axis=0)
    faces=ids.reshape(-1,3)
    z=local[first,2].copy()
    if np.abs(local[:,2]-z[ids]).max()>1e-5:
        raise RuntimeError('The native source is inconsistent across a clipped cell edge')
    return points,faces,z


def taper_open_rim(points,z,free,pinned):
    segments=points[free]
    tree=shapely.STRtree(shapely.linestrings(segments))
    lookup=tree.nearest(shapely.points(points))
    closest=segments[lookup]
    delta=closest[:,1]-closest[:,0]
    u=np.clip(np.sum((points-closest[:,0])*delta,axis=1)/np.sum(delta*delta,axis=1),0.,1.)
    distance=np.linalg.norm(points-(closest[:,0]+u[:,None]*delta),axis=1)
    edge_trim=np.maximum(z[free]-FREE_EDGE_TARGET,0.)[lookup]
    depth=(edge_trim[:,0]*(1.-u)+edge_trim[:,1]*u)*np.clip(1.-distance/TAPER_M,0.,1.)
    depth[pinned]=0.
    lowered=z-depth
    edge=np.unique(free)
    movable=np.setdiff1d(edge,pinned)
    if lowered[movable].max()>FREE_EDGE_TARGET+1e-5 or lowered[edge].max()>TROUGH-.01:
        raise RuntimeError('Free or pinned rim vertices fail their low-wave clearance')
    return lowered,float(depth.max())


def separation(triangles,meshes):
    results={}
    for name in ('cudem','submerged'):
        old,index=meshes[name]
        values=[]
        area=0.
        for i,poly in enumerate(shapely.polygons(triangles[:,:,:2])):
            for j in index.query(poly,predicate='intersects'):
                overlap=poly.intersection(shapely.Polygon(old[j,:,:2]))
                if overlap.area<=1e-10:
                    continue
                area+=overlap.area
                for xy in shapely.get_coordinates(overlap):
                    values.append(vertical_z(triangles[i],xy)-vertical_z(old[j],xy))
        results[name]=dict(area_m2=area,minimum_vertical_separation_m=min(values,default=None))
    return results


def ray_check(mesh):
    result=[]
    for scene in ('day','morning'):
        record=json.loads((OUTPUT/'packaged'/f'{scene}-black-source.json').read_text(encoding='utf-8'))
        e,n,z,heading,pitch,fov=record['camera']
        h,w=record['dimensions'][1],record['dimensions'][0]
        for row in record['samples']:
            d=camera_ray(*row['uv'],h/w,heading,pitch,fov)
            point=triangle_hits(mesh,np.array([e,n,z]),d/np.linalg.norm(d),maximum=290.)
            result.append(dict(scene=scene,pixel=row['pixel'],group=row['group'],hit=point))
    return result


def walk_plan():
    folder=OUTPUT/'source-closure'
    xy,faces=read_mesh(folder/'source_closure.obj')
    new=xy[faces]
    surfaces=local_meshes()
    old=np.concatenate([surfaces[name][0] for name in LAND])
    new_polys=shapely.polygons(new[:,:,:2])
    new_footprint=shapely.union_all(new_polys)
    old_polys=shapely.polygons(old[:,:,:2])
    joined=new_footprint.boundary.intersection(shapely.union_all(old_polys).boundary.buffer(3e-6))
    parts=[path for path in shapely.get_parts(joined) if path.geom_type=='LineString' and path.length>.20]
    floor_tris=np.concatenate((old,new))
    tree=shapely.STRtree(shapely.polygons(floor_tris[:,:,:2]))
    candidates=[]
    for path in parts:
        coord=shapely.get_coordinates(path)
        for a,b in zip(coord,coord[1:]):
            delta=b-a
            length=np.linalg.norm(delta)
            if length<.20:
                continue
            tangent=delta/length
            normal=np.array([-tangent[1],tangent[0]])
            center=(a+b)*.5
            if not new_footprint.covers(shapely.Point(center+.08*normal)):
                normal=-normal
            start,end=center-1.4*normal,center+1.55*normal
            if not new_footprint.covers(shapely.Point(end).buffer(.37)):
                continue
            heights=[]
            for fraction in np.linspace(0,1,17):
                for width in (-.37,0.,.37):
                    pos=start+fraction*(end-start)+width*tangent
                    ids=tree.query(shapely.Point(pos),predicate='intersects')
                    heights.append(max((vertical_z(floor_tris[i],pos) for i in ids),default=-10.))
            if min(heights)>.96 and not new_footprint.intersects(shapely.Point(start).buffer(.37)):
                candidates.append(dict(start=start.tolist(),end=end.tolist(),normal=normal.tolist(),
                    center=center.tolist(),minimum_strip_height_m=min(heights),start_center_height_m=heights[1]))
    if not candidates:
        raise RuntimeError('No supported dry capsule crossing found along the repaired join')
    chosen=max(candidates,key=lambda item:item['minimum_strip_height_m'])
    with (folder/'crossing-plan.json').open('x',encoding='utf-8') as stream:
        json.dump(chosen,stream,indent=2)
    print(json.dumps(chosen,indent=2),flush=True)


def raw_geometry(make_candidate=False):
    data,xyz,occupied,support,parts,candidates,rows=components_data()
    if len(candidates)!=1:
        raise RuntimeError('Expected one complete raw-source component for the supported black wedge samples')
    index,=candidates
    footprint=parts[index]
    points,faces,source_z=clip_source(xyz,footprint)
    xy=points[faces]
    determinant=np.linalg.det(xy[:,1:]-xy[:,:1])
    nondegenerate=np.abs(determinant)>=1e-12
    discarded_area_m2=float(np.abs(determinant[~nondegenerate]).sum()*.5)
    faces=faces[nondegenerate]
    determinant=determinant[nondegenerate]
    meshes=local_meshes()
    terrain=np.concatenate([meshes[key][0] for key in LAND],axis=0)
    join_tree=shapely.STRtree(shapely.polygons(terrain[:,:,:2]))
    z=source_z.copy()
    boundary=occupied.boundary.buffer(4*TOLERANCE)
    pinned=[]
    counts=Counter(tuple(sorted((a,b))) for face in faces for a,b in zip(face,np.roll(face,-1)))
    rim=[pair for pair,count in counts.items() if count==1]
    exact=[]
    free=[]
    for pair in rim:
        s=shapely.LineString(points[np.array(pair)])
        (exact if boundary.covers(s) else free).append(pair)
    for i in sorted({v for pair in exact for v in pair}):
        hits=join_tree.query(shapely.Point(points[i]).buffer(4*TOLERANCE),predicate='intersects')
        heights=[vertical_z(terrain[j],points[i]) for j in hits]
        if not heights or max(heights)-min(heights)>.001:
            raise RuntimeError(f'Ambiguous shared land geometry at {points[i]}: {heights}')
        z[i]=heights[0]
        pinned.append(i)
    free=np.asarray(free)
    pin_change=float(np.abs(z-source_z).max())
    free_before=float(z[free].max())
    trim=0.
    if make_candidate:
        z,trim=taper_open_rim(points,z,free,pinned)
    vertices=np.column_stack((points,z))
    faces[determinant<0]=faces[determinant<0,::-1]
    triangles=vertices[faces]
    open_vertices=np.unique(free)
    lengths=np.linalg.norm(np.diff(points[free],axis=1)[:,0,:],axis=1)
    exposed=z[free].max(axis=1)>(TROUGH if make_candidate else TROUGH-.025)
    grades=face_grades(triangles)
    steep=triangles[grades>.46]
    dry_grade=float(grades[triangles[:,:,2].max(axis=1)>.825].max())
    footprint_render=shapely.union_all(shapely.polygons(triangles[:,:,:2]),grid_size=TOLERANCE)
    bed_overlap=separation(triangles,meshes)
    rays=ray_check(triangles)
    result=dict(source=data,footprint_m2=footprint.area,bounds=footprint.bounds,vertices=len(vertices),faces=len(faces),
        reviewed_samples=len(rows),fixed_vertices=len(pinned),pin_change_max_m=pin_change,
        artistic_wet_rim_trim_max_m=trim,original_open_rim_peak_m=free_before,bed_overlap=bed_overlap,
        highest_open_z_m=float(z[open_vertices].max()),open_z_range_m=[float(z[open_vertices].min()),float(z[open_vertices].max())],
        open_rim_m=float(lengths.sum()),potentially_exposed_rim_m=float(lengths[exposed].sum()),
        exposed_segments=points[free[exposed]].tolist(),
        grade_p95_max=[float(np.quantile(grades,.95)),float(grades.max())],dry_zone_grade_max=dry_grade,
        above_46pct_faces=len(steep),above_46pct_peak_z_m=float(steep[:,:,2].max()) if len(steep) else None,
        above_46pct_area_m2=float(shapely.area(shapely.polygons(steep[:,:,:2])).sum()) if len(steep) else 0.,
        overlap_retained_land_m2=footprint_render.intersection(occupied).area,
        area_outside_native_support_m2=footprint_render.difference(support).area,
        footprint_error_m2=footprint_render.symmetric_difference(footprint).area,discarded_roundoff_area_m2=discarded_area_m2,
        art_low_wave_m=TROUGH,open_rim_margin_m=TROUGH-float(z[open_vertices].max()),
        unpinned_rim_margin_m=TROUGH-float(z[np.setdiff1d(open_vertices,pinned)].max()),
        rendered_ray_hits=sum(row['hit'] is not None for row in rays),ray_samples=rays,
        disposition=('Source-supported attached land with a small tapered wet-rim adjustment, pending native trial.'
                     if make_candidate else 'Raw-source feasibility. An observed or conservatively exposed rim needs adjustment.'))
    folder=OUTPUT/'source-closure'
    if make_candidate:
        if (pin_change>.09 or trim>.035 or dry_grade>.46 or grades.max()>.70 or np.any(exposed)
                or (len(steep) and steep[:,:,2].max()>.825)
                or result['overlap_retained_land_m2']>1e-5 or result['area_outside_native_support_m2']>2e-5
                or result['footprint_error_m2']>1e-5 or result['rendered_ray_hits']<35
                or any(row['minimum_vertical_separation_m'] is not None and row['minimum_vertical_separation_m']<.25
                       for row in bed_overlap.values())):
            raise RuntimeError(f'Source closure failed a numerical guard: '
                               f'{ {k:v for k,v in result.items() if k not in ("source","ray_samples","exposed_segments")} }')
        folder.mkdir()
        with (folder/'source_closure.obj').open('x',encoding='ascii') as stream:
            stream.write('# NOAA 10335 land in local E/N/Z metres. Fixed original joins and bounded wet rim.\n')
            np.savetxt(stream,vertices,fmt='v %.8f %.8f %.8f')
            np.savetxt(stream,faces+1,fmt='f %d %d %d')
    with (folder/'audit.json' if make_candidate else OUTPUT/'raw-geometry.json').open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps({k:v for k,v in result.items() if k not in ('exposed_segments','source','ray_samples')},indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('survey','raw-geometry','build','walk-plan'))
    args=parser.parse_args()
    {'survey':survey,'raw-geometry':raw_geometry,'build':lambda:raw_geometry(True),'walk-plan':walk_plan}[args.action]()
