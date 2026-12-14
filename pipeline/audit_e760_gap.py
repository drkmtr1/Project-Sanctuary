"""Measure source and existing-mesh coverage around the E760 shoreline gap."""
from pathlib import Path
import json
import numpy as np
import shapely
from build_lanikai_shore_smooth_experiment import DERIVED,ROOT,read_mesh
from build_lanikai_shallow_floor_experiment import offshore_heights

ORIGIN=np.array([.1,-.11]);LO=np.array([700,-210]);HI=np.array([830,-100]);HALO=10
PATHS={
 'shore':'noaa_10335_e121_joined_shallow_trial/shore_1m.obj',
 'fill':'noaa_10335_e121_joined_shallow_trial/shore_gap_waterguided_trial.obj',
 'coast5':'noaa_10335_coast_detail_experiment_compact/coast_5m_cutout.obj',
 'coast1':'noaa_10335_e462_joined_shore_trial/coast_1m_inset.obj',
 'connector':'noaa_10335_e462_joined_shore_trial/coast_1m_5m_connector.obj',
 'background':'noaa_10335_lanikai_cutout_experiment/aoi_10m.obj',
 'seabed':'noaa_cudem_9428/bay_seabed_10m.obj',
}
surfaces={}
for name,relative in PATHS.items():
 v,f=read_mesh(DERIVED/relative);xyz=v[f];xy=xyz[:,:,:2];near=((xy.min(axis=1)<=ORIGIN+HI+HALO)&(xy.max(axis=1)>=ORIGIN+LO-HALO)).all(axis=1)
 surfaces[name]=shapely.union_all(shapely.polygons(xy[near]),grid_size=.001)
ground=shapely.union_all([v for k,v in surfaces.items() if k!='seabed'],grid_size=.001);bed=surfaces['seabed']
east,north=np.meshgrid(np.arange(LO[0],HI[0]),np.arange(LO[1],HI[1]));xy=np.column_stack((east.ravel()+ORIGIN[0]+.5,north.ravel()+ORIGIN[1]+.5));points=shapely.points(xy)
land=shapely.covers(ground,points);oceanbed=shapely.covers(bed,points);gap=~land&~oceanbed
z=offshore_heights(ORIGIN,LO,HI);finite=np.isfinite(z[:-1,:-1]).ravel()
roi=(xy[:,0]>=740)&(xy[:,0]<790)&(xy[:,1]>=-170)&(xy[:,1]<-125)
report={'bounds_east_north_m':[*list(ORIGIN+LO),*list(ORIGIN+HI)],'grid_cell_m':1,'coverage_by_cell_centers':{'total':int(len(xy)),'ground':int(land.sum()),'seabed':int(oceanbed.sum()),'gap':int(gap.sum()),'gap_with_finite_cudem':int((gap&finite).sum()),'roi_gap':int((gap&roi).sum()),'roi_gap_with_finite_cudem':int((gap&roi&finite).sum())},'sources':PATHS,'limitations':'XY coverage at 1 m cell centers only; CUDEM and NOAA land vertical datums differ, and this is not surveyed shoreline or proof of visible pixel attribution.'}
out=ROOT/'reports/local/e760-gap-audit.json';out.write_text(json.dumps(report,indent=2));print(json.dumps(report['coverage_by_cell_centers'],indent=2))
