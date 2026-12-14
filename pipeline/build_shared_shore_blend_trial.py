"""Trial a reusable, water-guided regrade over an entire shared shore seam.

Inputs are the current v46 paired shore and gap-fill meshes. NOAA's dated
C-CAP water class is used deterministically only as a loose guide, never as a
surveyed shoreline or an ML input. Height changes are artistic; unaligned
vertical datums remain unresolved. Original topology and open edges stay fixed.
"""
from collections import defaultdict
import argparse
import json
from pathlib import Path
import numpy as np
import rasterio
from pyproj import Transformer
from build_lanikai_shore_smooth_experiment import DERIVED,ROOT,WATER_Z_M,read_mesh
from build_e462_gentle_floor_experiment import grades,mesh_edges

PAIRS={
 'beach':('noaa_10335_e121_joined_shallow_trial/shore_1m.obj','noaa_10335_e121_joined_shallow_trial/shore_gap_waterguided_trial.obj'),
 'coast':('noaa_10335_e462_joined_shore_trial/coast_1m_inset.obj','noaa_10335_e462_far_toe_matched_experiment/e462_far_toe_visible.obj'),
 'lanikai':('noaa_10335_lanikai_experiment/lanikai_1m_inset.obj','noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj'),
}
GUIDES={'beach':'kailua_water_window.tif','coast':'kailua_water_window.tif','lanikai':'lanikai_water_window.tif'}

def feather(d,inner,outer):
 t=np.clip((d-inner)/(outer-inner),0,1)
 return 1-t*t*(3-2*t)

def build(pair):
 output=DERIVED/('noaa_shared_shore_blend_trial' if pair=='beach' else f'noaa_shared_shore_blend_{pair}_trial')
 if output.exists():raise FileExistsError(f'Refusing overwrite: {output}')
 inputs=dict(zip(('shore_1m','shore_gap_waterguided_trial'),(DERIVED/path for path in PAIRS[pair])))
 sources={n:read_mesh(p) for n,p in inputs.items()};boundaries=defaultdict(list)
 for name,(v,f) in sources.items():
  for (a,b),count in mesh_edges(f).items():
   if count==1:boundaries[tuple(sorted((tuple(v[a]),tuple(v[b]))))].append(name)
 frozen=set();shared=[]
 for edge,names in boundaries.items():
  if len(set(names))==2:shared.append(edge)
  else:frozen.update(edge)
 all_seam=np.asarray(sorted({v for edge in shared for v in edge}))
 if len(all_seam)<10:raise RuntimeError('Unexpected shared seam extent')
 lon,lat=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat'];e0,n0=Transformer.from_crs(4326,6634,always_xy=True).transform(lon,lat)
 guide=ROOT/'data/raw/noaa_ccap_2021/water'/GUIDES[pair];radius=5 if pair=='coast' else 0
 with rasterio.open(guide) as src:
  transform=Transformer.from_crs(6634,src.crs,always_xy=True);water=np.zeros(len(all_seam),dtype=bool);covered=np.ones(len(all_seam),dtype=bool)
  offsets=[(0,0)] if not radius else [(0,0),(radius,0),(-radius,0),(0,radius),(0,-radius)]
  for dx,dy in offsets:
   coords=[transform.transform(e0+x+dx,n0+y+dy) for x,y,z in all_seam]
   inside=np.asarray([(src.bounds.left<=x<src.bounds.right and src.bounds.bottom<y<=src.bounds.top) for x,y in coords]);covered&=inside
   values=np.fromiter((int(value[0]) for value in src.sample(coords)),dtype=np.int32,count=len(coords));water|=inside&(values==1)
 if not covered.all():raise RuntimeError('Water guide does not cover all requested seam samples')
 seam=all_seam[water&(all_seam[:,2]<1.3)]
 if len(seam)<10:raise RuntimeError('Insufficient classified-water seam support')
 meshes={};changed_by_name={};audit={};proposed={}
 for name,(vertices,faces) in sources.items():
  x,y,z=vertices.T;lo=seam[:,:2].min(axis=0)-12;hi=seam[:,:2].max(axis=0)+12
  eligible=np.flatnonzero((x>lo[0])&(x<hi[0])&(y>lo[1])&(y<hi[1])&(z<1.3));distance=np.full(len(vertices),1e6)
  for start in range(0,len(eligible),500):
   ids=eligible[start:start+500];distance[ids]=np.sqrt(((vertices[ids,None,:2]-seam[None,:,:2])**2).sum(axis=2).min(axis=1))
  delta=-np.minimum(np.maximum(z-.40,0),.50)*feather(distance,1,12)*feather(z,1.08,1.3)
  ids=np.flatnonzero(np.abs(delta)>.0005);delta[ids]=[0 if tuple(vertices[i]) in frozen else delta[i] for i in ids];delta=np.round(delta,3)
  proposed[name]=delta
 # Use the same factor on both meshes so every matching seam vertex stays
 # identical; back off if the requested blend would create a steep face.
 factor=None
 for candidate in (1.,.75,.5,.25,.125,.0625):
  safe=True
  for name,(vertices,faces) in sources.items():
   delta=np.round(proposed[name]*candidate,3);touched=(delta[faces]!=0).any(axis=1)
   if not touched.any():safe=False;break
   xy=vertices[faces[touched],:2];operator=np.linalg.inv(xy[:,1:]-xy[:,:1])@np.array([[-1,1,0],[-1,0,1]])
   before=grades(operator,faces[touched],vertices[:,2]);later=grades(operator,faces[touched],vertices[:,2]+delta)
   if ((before<=.5)&(later>.5)).any():safe=False;break
  if safe:factor=candidate;break
 protected=set();local_deltas=None
 if factor is None:
  # Preserve the matched seam while reducing changes only at faces that
  # would cross the grade limit. Iterate because neighboring faces can be
  # affected by a reduction at a shared vertex.
  local_deltas={name:delta.copy() for name,delta in proposed.items()}
  index={name:{tuple(vertices[i]):i for i in np.flatnonzero(delta)} for name,(vertices,_) in sources.items() for delta in [local_deltas[name]]}
  for iteration in range(40):
   unsafe=set()
   for name,(vertices,faces) in sources.items():
    delta=local_deltas[name];touched=(delta[faces]!=0).any(axis=1)
    if not touched.any():continue
    local_faces=faces[touched];xy=vertices[local_faces,:2];operator=np.linalg.inv(xy[:,1:]-xy[:,:1])@np.array([[-1,1,0],[-1,0,1]])
    before=grades(operator,local_faces,vertices[:,2]);later=grades(operator,local_faces,vertices[:,2]+delta)
    for i in np.unique(local_faces[(before<=.5)&(later>.5)]):
     if delta[i]!=0:unsafe.add(tuple(vertices[i]))
   if not unsafe:break
   protected.update(unsafe);did_change=False
   for name,lookup in index.items():
    for key in unsafe:
     i=lookup.get(key)
     if i is not None:
      old=local_deltas[name][i];new=np.round(old*.5,3)
      if abs(new)>=abs(old) and old!=0:new=0.
      local_deltas[name][i]=new;did_change|=new!=old
   if not did_change:raise RuntimeError('Slope protection stalled; no output written')
  else:raise RuntimeError('Slope protection did not converge; no output written')
 for name,(vertices,faces) in sources.items():
  z=vertices[:,2];delta=local_deltas[name] if local_deltas is not None else np.round(proposed[name]*factor,3);after=vertices.copy();after[:,2]+=delta;touched=(delta[faces]!=0).any(axis=1)
  if not touched.any():raise RuntimeError('No changed faces '+name)
  xy=vertices[faces[touched],:2];operator=np.linalg.inv(xy[:,1:]-xy[:,:1])@np.array([[-1,1,0],[-1,0,1]])
  before=grades(operator,faces[touched],z);later=grades(operator,faces[touched],after[:,2]);introduced=int(((before<=.5)&(later>.5)).sum())
  audit[name]={'modified_vertices':int(np.count_nonzero(delta)),'modified_vertices_at_or_above_water_before':int(((delta!=0)&(z>=WATER_Z_M)).sum()),'max_lowering_m':float(-delta.min()),'changed_faces':int(touched.sum()),'new_faces_over_50pct_grade':introduced,'max_grade_before':float(before.max()),'max_grade_after':float(later.max())}
  if introduced:raise RuntimeError(f'{name}: introduced {introduced} steep faces; no output written')
  meshes[name]=(after,faces);changed_by_name[name]={tuple(vertices[i]):delta[i] for i in np.flatnonzero(delta)}
 for edge in shared:
  for v in edge:
   if changed_by_name['shore_1m'].get(v,0)!=changed_by_name['shore_gap_waterguided_trial'].get(v,0):raise RuntimeError('Shared seam mismatch')
 changed_shared={v for edge in shared for v in edge if v in changed_by_name['shore_1m']}
 if not changed_shared:raise RuntimeError('No shared seam changes')
 audit.update({'pair':pair,'common_blend_factor':factor,'locally_protected_vertices':len(protected),'inputs':{name:path.relative_to(ROOT).as_posix() for name,path in inputs.items()},'shared_seam_vertices':len(all_seam),'water_guided_seam_vertices':len(seam),'changed_shared_vertices':len(changed_shared),'water_guide':guide.relative_to(ROOT).as_posix(),'water_guide_search_radius_m':radius,'seam_bounds_east_north_m':[float(seam[:,0].min()),float(seam[:,1].min()),float(seam[:,0].max()),float(seam[:,1].max())],'limitations':'Only this shared pair is corrected; other mesh boundaries and genuine gaps require separate coverage. Artistic local regrade, not surveyed bathymetry or a datum conversion. Test images, transitions, water and collision before adoption.'})
 output.mkdir(parents=True)
 for name,(v,f) in meshes.items():
  with (output/(name+'.obj')).open('x',encoding='ascii',newline='\n') as out:
   out.write('# Water-guided shared shoreline trial, local east/north/height metres.\n');np.savetxt(out,v,fmt='v %.3f %.3f %.3f');np.savetxt(out,f+1,fmt='f %d %d %d')
 (output/'audit.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8');print(json.dumps(audit,indent=2))

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--pair',choices=tuple(PAIRS),default='beach');build(parser.parse_args().pair)
