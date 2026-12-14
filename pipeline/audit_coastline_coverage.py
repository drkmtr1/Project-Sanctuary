"""Inventory water-classified gaps between current visible coastal meshes.

Deterministic comparison only; NOAA C-CAP data is not used for ML. Missing
water-guide coverage is retained as unknown. The output is an audit, not a fill.
"""
import json
import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.transform import from_origin
from rasterio.warp import reproject,Resampling
from pyproj import Transformer
import shapely
from shapely.geometry import shape as geometry_shape
import build_v44_shoreline_gate as mesh_raster
from build_lanikai_shore_smooth_experiment import DERIVED,ROOT,read_mesh

west,south,east,north=(-256.,-850.,1600.,512.);spacing=1.;mesh_raster.BOUNDS=(west,south,east,north);mesh_raster.CELL_M=spacing
shape=(int((north-south)/spacing),int((east-west)/spacing));land=np.full(shape,-np.inf);bed=np.full(shape,-np.inf)
paths=mesh_raster.SOURCES.copy();paths['SM_Shore_1m_Provisional']='noaa_10335_e121_joined_shallow_trial/shore_1m.obj';paths['Shallow waterguided trial']='noaa_10335_e121_joined_shallow_trial/shore_gap_waterguided_trial.obj'
paths.update({'SM_Lanikai_1m_Provisional':'noaa_10335_lanikai_experiment/lanikai_1m_inset.obj','SM_Lanikai_Stitch_Provisional':'noaa_10335_lanikai_experiment/lanikai_stitch.obj','SM_Lanikai_Corner_Provisional':'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj','Mokulua CUDEM - provisional MSL datum':'noaa_cudem_9428/mokulua_land.obj'})
for label,relative in paths.items():
 v,f=read_mesh(DERIVED/relative);mesh_raster.rasterize_top(bed if label=='CUDEM seabed - provisional' else land,v,f);print('RASTERIZED',label,flush=True)
lon,lat=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat'];e0,n0=Transformer.from_crs(4326,6634,always_xy=True).transform(lon,lat)
dst=from_origin(e0+west,n0+north,spacing,spacing);local=from_origin(west,north,spacing,spacing)
water=np.full(shape,255,dtype=np.uint8)
for guide in ('kailua_water_window.tif','lanikai_water_window.tif'):
 temp=np.full(shape,255,dtype=np.uint8)
 with rasterio.open(ROOT/'data/raw/noaa_ccap_2021/water'/guide) as src:
  reproject(rasterio.band(src,1),temp,src_transform=src.transform,src_crs=src.crs,dst_transform=dst,dst_crs='EPSG:6634',dst_nodata=255,resampling=Resampling.nearest)
 water[temp!=255]=temp[temp!=255]
cudem=np.full(shape,-9999,dtype=np.float32)
with rasterio.open(ROOT/'data/raw/noaa_cudem_9428/kailua_bay_window.tif') as src:
 reproject(rasterio.band(src,1),cudem,src_transform=src.transform,src_crs=src.crs,src_nodata=src.nodata,dst_transform=dst,dst_crs='EPSG:6634',dst_nodata=-9999,resampling=Resampling.bilinear)
wet=water==1;known=np.isfinite(land)|np.isfinite(bed);supported=np.isfinite(cudem)&(cudem>-9999)&(cudem<=1.1);gap=wet&~known;candidate=gap&supported
components=[]
for geom,val in shapes(candidate.astype(np.uint8),mask=candidate,transform=local,connectivity=8):
 if val!=1:continue
 poly=geometry_shape(geom)
 if poly.area>=25:components.append({'area_m2':round(float(poly.area),2),'bounds_east_north_m':[round(float(x),2) for x in poly.bounds]})
components.sort(key=lambda row:-row['area_m2'])
result={'bounds_east_north_m':[west,south,east,north],'sample_spacing_m':spacing,'mesh_sources':paths,'water_guide_unknown_cells':int((water==255).sum()),'water_class_cells':int(wet.sum()),'water_cells_without_visible_ground_or_bed':int(gap.sum()),'gap_cells_with_cudem_support':int(candidate.sum()),'components_at_least_25m2':components,'limitations':'One-meter center-sampled XY coverage, not pixel attribution, collision, present-day coastline, surveyed bathymetry or a vertical-datum conversion. Existing land and bed can overlap; small and unsupported gaps are not filled. C-CAP classification is dated and restricted from ML use.'}
(ROOT/'reports/local/coastline-coverage-audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ('mesh_sources','components_at_least_25m2')},indent=2));print('COMPONENTS',len(components),flush=True)
