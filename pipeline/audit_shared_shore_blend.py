"""Measure approximate dry-to-wet change from the shared-shore candidate."""
import argparse,json
from pathlib import Path
import numpy as np
import build_v44_shoreline_gate as raster
from build_lanikai_shore_smooth_experiment import DERIVED,ROOT,read_mesh

parser=argparse.ArgumentParser();parser.add_argument('--pair',choices=('beach','coast','lanikai'),default='beach');pair=parser.parse_args().pair
folders={'beach':('noaa_10335_e121_joined_shallow_trial','noaa_shared_shore_blend_trial'), 'coast':('noaa_10335_e462_joined_shore_trial','noaa_shared_shore_blend_coast_trial'), 'lanikai':('noaa_10335_lanikai_experiment','noaa_shared_shore_blend_lanikai_trial')}
sources={'beach':('shore_1m.obj','shore_gap_waterguided_trial.obj'), 'coast':('coast_1m_inset.obj',None), 'lanikai':('lanikai_1m_inset.obj',None)}
second={'coast':DERIVED/'noaa_10335_e462_far_toe_matched_experiment/e462_far_toe_visible.obj','lanikai':DERIVED/'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj'}
raster.BOUNDS={'beach':(-100,-125,400,200),'coast':(510,-180,630,-110),'lanikai':(1150,-480,1270,-350)}[pair];raster.CELL_M=.5
west,south,east,north=raster.BOUNDS;shape=(round((north-south)/.5),round((east-west)/.5));surfaces=[]
for i,folder in enumerate(folders[pair]):
 height=np.full(shape,-np.inf)
 paths=[DERIVED/f'{folder}/shore_1m.obj',DERIVED/f'{folder}/shore_gap_waterguided_trial.obj'] if i else [DERIVED/f'{folder}/{sources[pair][0]}', DERIVED/f'{folder}/{sources[pair][1]}' if sources[pair][1] else second[pair]]
 for path in paths:
  vertices,faces=read_mesh(path);raster.rasterize_top(height,vertices,faces)
 surfaces.append(height)
before,after=surfaces;finite=np.isfinite(before)&np.isfinite(after);changed=finite&(before>=raster.WATER_Z_M)&(after<raster.WATER_Z_M)
result={'pair':pair,'raster_spacing_m':raster.CELL_M,'sampled_dry_to_wet_texels':int(changed.sum()),'approx_dry_to_wet_area_m2':float(changed.sum()*raster.CELL_M**2),'finite_texels':int(finite.sum()),'limitations':'Sampled two-mesh top surface only, using an approximate fixed water plane; excludes other actors, moving water, vertical datum differences and survey uncertainty.'}
out=ROOT/f'reports/local/shared-shore-{pair}-dry-to-wet.json';out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
