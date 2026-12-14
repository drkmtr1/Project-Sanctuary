"""Build a bounded Lanikai coast/seabed collision trial using CUDEM support.

Matches existing land and visual-bed rims. Separate hidden collision extends
under the original noncolliding seabed. Vertical datums are not aligned.
"""
import json
import sys
from pathlib import Path
import numpy as np
import shapely
import build_e462_far_toe_collision_experiment as base
from build_e462_shore_floor_experiment import DERIVED,ROOT,ORIGIN,WATER_Z_M,project_to_edges,smoothstep
from build_lanikai_shallow_floor_experiment import BED,CUDEM

base.LO=np.array([1140,-405]);base.HI=np.array([1210,-350])
collision_only='--collision-only' in sys.argv
OUTPUT=DERIVED/('noaa_10335_lanikai_route_collision_only_trial' if collision_only else 'noaa_10335_lanikai_route_supported_floor_trial')
if OUTPUT.exists():raise FileExistsError(f'Refusing to overwrite {OUTPUT}')
paths=[DERIVED/'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj',DERIVED/'noaa_10335_lanikai_experiment/lanikai_stitch.obj',DERIVED/'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj',DERIVED/'noaa_10335_lanikai_cutout_experiment/aoi_10m.obj',DERIVED/'noaa_10335_coast_detail_experiment_compact/coast_5m_cutout.obj']
ground=base.local_faces(paths,10);bed=base.local_faces([BED],15)
occupied=shapely.union_all(shapely.polygons(ground[:,:,:2]),grid_size=.001);bed_area=shapely.union_all(shapely.polygons(bed[:,:,:2]),grid_size=.001)
seam=base.opening_edges(ground,occupied);bed_rim=base.opening_edges(bed,bed_area)
if not len(seam) or not len(bed_rim):raise RuntimeError('Missing attachment boundaries')
corners,source_height,missing=base.supported_cells();centers=corners+.5
distances,_=project_to_edges(centers,seam);eligible=distances.min(axis=1)<=40
west,south=corners[eligible].T;lattice=shapely.box(west,south,west+1,south+1)
space=shapely.difference(lattice,occupied,grid_size=.001)
surfaces=(shapely.difference(space,bed_area,grid_size=.001),shapely.intersection(space,bed_area,grid_size=.001))
groups=[[tri for tile in tiles for part in base.polygonal(tile) for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(part))] for tiles in surfaces]
if any(not group for group in groups):raise RuntimeError('Missing visible or collision region')
footprints=[shapely.union_all(group) for group in groups]
overlap=float(footprints[0].intersection(bed_area).area);ground_overlap=max(float(part.intersection(occupied).area) for part in footprints)
if overlap>.0001 or ground_overlap>.0001:raise RuntimeError('Proposed fill overlaps existing surface')
faces_xy=[[tuple(tuple(round(axis,3) for axis in p) for p in triangle.exterior.coords[:3]) for triangle in group] for group in groups]
points=np.array(sorted({p for faces in faces_xy for face in faces for p in face}));ids={tuple(p):i for i,p in enumerate(points)}
visible,hidden=[np.asarray([[ids[p] for p in face] for face in faces]) for faces in faces_xy];faces=np.vstack((visible,hidden))
base_height=base.make_bed_profile(bed,bed_rim,source_height);seam_base,_=base_height(seam[:,:,:2].reshape(-1,2));offsets_at_seam=seam[:,:,2]-seam_base.reshape(-1,2)
ground_dist,seam_levels=project_to_edges(points,seam);_,offsets=project_to_edges(points,np.dstack((seam[:,:,:2],offsets_at_seam)));idx=np.arange(len(points));nearest=ground_dist.argmin(axis=1);near=ground_dist[idx,nearest];pin=near<=.001;fixed=seam_levels[idx,nearest]
if np.any((ground_dist<=.001)&(abs(seam_levels-fixed[:,None])>.004)):raise RuntimeError('Conflicting land seam elevations')
weights=np.exp(-(ground_dist-near[:,None])/1.0);correction=(weights*offsets).sum(axis=1)/weights.sum(axis=1);height,bed_near=base_height(points)
rim=footprints[0].boundary.intersection(bed_area.boundary);rim_dist=shapely.distance(rim,shapely.points(points));taper=smoothstep(rim_dist/np.maximum(rim_dist+near,1e-7))
z=height+correction*(1-smoothstep(near/15)) if collision_only else height+correction*taper*(1-smoothstep(near/7));z[pin]=fixed[pin]
if not np.isfinite(z).all():raise RuntimeError('Missing source elevations')
xyz=np.column_stack((points,np.round(z,3)));a,b,c=xyz[faces].transpose(1,0,2);norm=np.cross(b-a,c-a);areas=abs(norm[:,2])/2
if (areas<1e-8).any():raise RuntimeError('Degenerate face')
faces[norm[:,2]<0]=faces[norm[:,2]<0][:,[0,2,1]];visible,hidden=np.split(faces,[len(visible)]);grade=np.linalg.norm(norm[:,:2],axis=1)/abs(norm[:,2])
bed_join=np.isin(idx,np.unique(visible))&(bed_near<=.001);differences=abs(xyz[bed_join,2]-height[bed_join])
if not collision_only and (not differences.size or differences.max()>.03):
 bad=np.flatnonzero(bed_join)[np.argmax(differences)] if differences.size else None
 raise RuntimeError(f'Unmatched visual seabed edge: {differences.size} samples, maximum {differences.max() if differences.size else None} m at {xyz[bad].tolist() if bad is not None else None}; land boundary pinned={bool(pin[bad]) if bad is not None else None}')
audit={'bounds_east_north_m':[*(ORIGIN+base.LO),*(ORIGIN+base.HI)],'bathymetry_source':CUDEM.relative_to(ROOT).as_posix(),'visible_area_m2':float(footprints[0].area),'hidden_area_m2':float(footprints[1].area),'visible_overlap_bed_m2':overlap,'overlap_existing_ground_m2':ground_overlap,'matched_land_vertices':int(pin.sum()),'max_land_error_m':float(abs(xyz[pin,2]-fixed[pin]).max()),'matched_bed_vertices':int(bed_join.sum()),'max_bed_error_m':float(differences.max()),'p95_bed_error_m':float(np.percentile(differences,95)),'max_grade':float(grade.max()),'area_over_50pct_grade_m2':float(areas[grade>.5].sum()),'missing_cudem_nodes':missing,'limitations':'Artistic correction between unaligned vertical datums. Local finite CUDEM-supported cells only; collision and visual behavior require Unreal testing.'}
OUTPUT.mkdir()
groups=[('collision',faces)] if collision_only else [('visible',visible),('collision',hidden)]
audit['limitations'] += ' Collision-only diagnostic can sit above existing visible bed; never install as a finished repair.' if collision_only else ''
for name,group in groups:audit[name+'_vertices']=base.write_mesh(OUTPUT/f'lanikai_route_floor_{name}.obj',xyz,group);audit[name+'_faces']=len(group)
(OUTPUT/'audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2))
