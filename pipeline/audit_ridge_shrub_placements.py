"""Audit illustrative shrub centers against local park and water guides."""
import json
from pathlib import Path
import rasterio
from pyproj import Transformer
import shapely
from shapely.geometry import Point, shape

root=Path(__file__).resolve().parents[1]
placements=json.loads((root/'config/ridge_shrubs.json').read_text())['placements']
if len(placements)!=6: raise RuntimeError('Expected six illustrative placements')
origin=json.loads((root/'config/aoi.json').read_text())['origin_lon_lat']
transformer=Transformer.from_crs(4326,6634,always_xy=True)
e,n=transformer.transform(*origin)
boundary=shape(json.loads((root/'data/raw/osm_kailua_park/park-boundary.geojson').read_text())['geometry'])
park=shapely.transform(boundary,transformer.transform,interleaved=False)
rows=[]
with rasterio.open(root/'data/raw/noaa_ccap_2021/water/kailua_water_window.tif') as water:
    for x,y,scale,yaw in placements:
        point=Point(e+x/100,n-y/100)
        value=next(water.sample([(point.x,point.y)],masked=True))[0]
        if not park.covers(point) or getattr(value,'mask',False) or int(value)!=0:
            raise RuntimeError('Placement outside park or unsupported by classified land')
        rows.append({'x_cm':x,'y_cm':y,'distance_to_osm_boundary_m':round(point.distance(park.boundary),2),'water_class':int(value)})
out=root/'reports/local/ridge-shrub-placement-audit.json'
out.write_text(json.dumps({'placements':rows,'limitations':'Crowdsourced boundary and dated 2021 water class; not a survey, current land cover, access guarantee or mapped plants.'},indent=2)+'\n')
print('RIDGE_SHRUB_PLACEMENT_AUDIT_OK',out)
