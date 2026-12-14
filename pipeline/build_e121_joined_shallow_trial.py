"""Regrade a bounded offshore seam on both adjoining terrain meshes.

This is an artistic correction for provisional mixed-datum terrain, not a
surveyed shoreline. Shared vertices move together; open borders stay fixed.
"""
from collections import defaultdict
import json
from pathlib import Path
import numpy as np
from build_lanikai_shore_smooth_experiment import DERIVED,ROOT,WATER_Z_M,read_mesh
from build_e462_gentle_floor_experiment import grades,mesh_edges

OUTPUT=DERIVED/'noaa_10335_e121_joined_shallow_trial'
INPUTS={'shore_1m':DERIVED/'noaa_10335_shore/shore_1m.obj','shore_gap_waterguided_trial':DERIVED/'noaa_cudem_9428/shore_gap_waterguided_trial.obj'}

def feather(distance,inner,outer):
 t=np.clip((distance-inner)/(outer-inner),0,1)
 return 1-t*t*(3-2*t)

def build():
 if OUTPUT.exists():raise FileExistsError(f'Refusing overwrite: {OUTPUT}')
 sources={name:read_mesh(path) for name,path in INPUTS.items()};boundaries=defaultdict(list)
 for name,(v,f) in sources.items():
  for (a,b),count in mesh_edges(f).items():
   if count==1:boundaries[tuple(sorted((tuple(v[a]),tuple(v[b]))))].append(name)
 frozen=set();shared=[]
 for edge,names in boundaries.items():
  if len(set(names))==2:shared.append(edge)
  else:frozen.update(edge)
 seam=np.asarray(sorted({vertex for edge in shared for vertex in edge if 95<=vertex[0]<=180 and 0<=vertex[1]<=105}))
 if len(seam)<100:raise RuntimeError('Unexpected seam support')
 meshes={};audit={};changed_by_name={}
 for name,(vertices,faces) in sources.items():
  x,y,z=vertices.T
  eligible=np.flatnonzero((x>100)&(x<175)&(y>0)&(y<110)&(z<1.3))
  d=np.full(len(vertices),1e6)
  for start in range(0,len(eligible),1000):
   ids=eligible[start:start+1000];d[ids]=np.sqrt(((vertices[ids,None,:2]-seam[None,:,:2])**2).sum(axis=2).min(axis=1))
  window=feather(abs(x-137.5),27.5,37.5)*feather(d,1,12)*feather(z,1.08,1.3)
  delta=-np.minimum(np.maximum(z-.40,0),.50)*window
  ids=np.flatnonzero(np.abs(delta)>.0005)
  delta[ids]=[0 if tuple(vertices[i]) in frozen else delta[i] for i in ids]
  delta=np.round(delta,3);after=vertices.copy();after[:,2]+=delta
  touched=(delta[faces]!=0).any(axis=1)
  if not touched.any():raise RuntimeError('No changed faces')
  xy=vertices[faces[touched],:2];jac=xy[:,1:]-xy[:,:1];operator=np.linalg.inv(jac)@np.array([[-1,1,0],[-1,0,1]])
  before=grades(operator,faces[touched],z);later=grades(operator,faces[touched],after[:,2]);introduced=int(((before<=.5)&(later>.5)).sum())
  if introduced:raise RuntimeError(f'{name}: introduced steep faces')
  audit[name]={'modified_vertices':int(np.count_nonzero(delta)),'modified_vertices_at_or_above_water_before':int(((delta!=0)&(z>=WATER_Z_M)).sum()),'max_lowering_m':float(-delta.min()),'changed_faces':int(touched.sum()),'changed_faces_at_or_above_water_before':int((vertices[faces[touched],2].max(axis=1)>=WATER_Z_M).sum()),'new_faces_over_50pct_grade':introduced,'max_grade_before':float(before.max()),'max_grade_after':float(later.max())}
  meshes[name]=(after,faces);changed_by_name[name]={tuple(vertices[i]):delta[i] for i in np.flatnonzero(delta)}
 for edge in shared:
  for vertex in edge:
   if changed_by_name['shore_1m'].get(vertex,0)!=changed_by_name['shore_gap_waterguided_trial'].get(vertex,0):raise RuntimeError('Shared seam displacement mismatch')
 if not any(any(v in changed_by_name['shore_1m'] for v in e) for e in shared):raise RuntimeError('Shared seam did not change')
 audit['limitations']='Artistic local regrade; changes some faces near and above approximate water plane; mixed datums are not corrected. Must check rendered joins and walkability.'
 OUTPUT.mkdir(parents=True)
 for name,(v,f) in meshes.items():
  with (OUTPUT/(name+'.obj')).open('x',encoding='ascii',newline='\n') as out:
   out.write('# Bounded joined shallow seam trial. Local east, north, height metres.\n');np.savetxt(out,v,fmt='v %.3f %.3f %.3f');np.savetxt(out,f+1,fmt='f %d %d %d')
 (OUTPUT/'audit.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8');print(json.dumps(audit,indent=2))

if __name__=='__main__':build()
