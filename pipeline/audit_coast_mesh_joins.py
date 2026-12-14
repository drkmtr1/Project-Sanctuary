"""Inventory exact low-elevation shared edges across the visible terrain."""
import json
from pathlib import Path
from build_lanikai_shore_smooth_experiment import DERIVED,ROOT,read_mesh
from build_e462_gentle_floor_experiment import mesh_edges
from build_v44_shoreline_gate import SOURCES

paths=SOURCES.copy();paths['SM_Shore_1m_Provisional']='noaa_10335_e121_joined_shallow_trial/shore_1m.obj';paths['Shallow waterguided trial']='noaa_10335_e121_joined_shallow_trial/shore_gap_waterguided_trial.obj'
paths.update({'SM_Lanikai_1m_Provisional':'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj','SM_Lanikai_Stitch_Provisional':'noaa_10335_lanikai_experiment/lanikai_stitch.obj','SM_Lanikai_Corner_Provisional':'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj','Mokulua CUDEM - provisional MSL datum':'noaa_cudem_9428/mokulua_land.obj'})
boundaries={}
for label,path in paths.items():
 v,f=read_mesh(DERIVED/path);edges=mesh_edges(f);boundaries[label]={tuple(sorted((tuple(v[a]),tuple(v[b])))) for (a,b),n in edges.items() if n==1 and min(v[a,2],v[b,2])<=1.3}
 print('SCANNED',label,len(boundaries[label]),flush=True)
labels=list(boundaries);pairs=[]
for i,a in enumerate(labels):
 for b in labels[i+1:]:
  shared=boundaries[a]&boundaries[b]
  if shared:
   points={v for edge in shared for v in edge};pairs.append({'actors':[a,b],'shared_edges':len(shared),'bounds_east_north_m':[min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]})
pairs.sort(key=lambda p:-p['shared_edges']);out={'mesh_count':len(paths),'pairs':pairs,'limitations':'Exact 3D boundary matches only at low elevations. Does not find nonmatching seams, overlapping surfaces, missing ground, or prove a seam is visible.'}
(ROOT/'reports/local/coast-mesh-joins.json').write_text(json.dumps(out,indent=2));print(json.dumps(pairs,indent=2))
