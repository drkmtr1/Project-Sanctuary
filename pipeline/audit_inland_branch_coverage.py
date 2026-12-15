"""Audit source-backed land coverage in the E1045 inland opening."""
from contextlib import ExitStack
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.merge import merge
import shapely

from build_lanikai_route_bed_replacement import V46_SURFACES, coast

ROOT=Path(__file__).resolve().parents[1]
LO=np.array([1020.,-700.]);HI=np.array([1070.,-330.])
origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
east0,north0=Transformer.from_crs('EPSG:4326','EPSG:6634',always_xy=True).transform(*origin)
box=shapely.box(*LO,*HI)
meshes={**V46_SURFACES,
 'Continuous seabed trial':'noaa_e760_open_shore_continuous_trial_coupled/continuous_bed.obj',
 'Retained continuous seabed trial':'noaa_e760_open_shore_continuous_trial_coupled/retained_bed.obj',
 'Combined shoreline replacement':'noaa_lanikai_route_bed_replacement_trial_coast_gaps/lanikai_route_replacement.obj'}
meshes={k:v for k,v in meshes.items() if k!='CUDEM seabed - provisional'}
footprints=[]
for label,path in meshes.items():
 file=coast.DERIVED/path
 if not file.exists():
  if label=='Combined shoreline replacement':continue
  raise FileNotFoundError(file)
 vertices,faces=coast.read_mesh(file);xy=vertices[faces,:2]
 near=((xy.max(axis=1)>=LO-1)&(xy.min(axis=1)<=HI+1)).all(axis=1)
 if near.any():footprints.append(shapely.intersection(shapely.union_all(shapely.polygons(xy[near]),grid_size=.001),box))
ground=shapely.union_all(footprints,grid_size=.001)
manifest=json.loads((ROOT/'data/raw/noaa_10335/aoi-manifest.json').read_text())
bounds=(east0+LO[0],north0+LO[1],east0+HI[0],north0+HI[1])
with ExitStack() as stack:
 sources=[stack.enter_context(rasterio.open(ROOT/t['path'])) for t in manifest['tiles']]
 arr,transform=merge(sources,bounds=bounds,res=1,nodata=-9999.,masked=True)
data=arr[0];rows,cols=np.indices(data.shape);x=transform.c+(cols+.5)*transform.a-east0;y=transform.f+(rows+.5)*transform.e-north0
valid=~np.ma.getmaskarray(data)&np.isfinite(data.data);covered=shapely.covers(ground,shapely.points(x,y));gap=valid&~covered
report={'bounds_local_east_north_m':[*LO.tolist(),*HI.tolist()],'sample_spacing_m':1,
 'valid_source_cells':int(valid.sum()),'uncovered_source_cells':int(gap.sum()),
 'uncovered_source_height_m':([float(data.data[gap].min()),float(data.data[gap].max())] if gap.any() else None),
 'mesh_footprint_area_m2':float(ground.area),'missing_optional_combined_actor':not (coast.DERIVED/meshes['Combined shoreline replacement']).exists(),
 'limitations':'Cell-center coverage of listed mesh projections; not a collision test or exact missing-area boundary. Approximate masks and local origin; source is NOAA NAVD88, water CUDEM datum differs.'}
out=ROOT/'reports/local/e1045-branch-coverage.json';out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
