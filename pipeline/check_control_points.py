"""Compare projected offsets with geodesic bearings for three public reference points.

These points check arithmetic and orientation, not surveyed elevation or a visual match.
"""
import json
import math
from pathlib import Path
from pyproj import Geod, Transformer

root = Path(__file__).resolve().parents[1]
origin = json.loads((root / 'config/aoi.json').read_text())['origin_lon_lat']
points = [
    ('Kailua Beach Park water monitoring site', -157.727858, 21.398494,
     'https://waterqualitydata-rtp-vip.epa.gov/provider/STORET/21HI/21HI-000193/'),
    ('Moku Nui federal boundary reference', -(157+41/60+56/3600), 21+23/60+30/3600,
     'https://www.govinfo.gov/content/pkg/FR-2015-08-21/pdf/2015-20617.pdf'),
    ('Moku Iki federal boundary reference', -(157+41/60+52/3600), 21+23/60+16/3600,
     'https://www.govinfo.gov/content/pkg/FR-2015-08-21/pdf/2015-20617.pdf'),
]
project = Transformer.from_crs('EPSG:4326', 'EPSG:6634', always_xy=True)
e0,n0 = project.transform(*origin)
geod = Geod(ellps='WGS84')
rows=[]
for name,lon,lat,url in points:
    e,n=project.transform(lon,lat)
    azimuth,_,distance=geod.inv(origin[0],origin[1],lon,lat)
    dx,dy=e-e0,n-n0
    grid_distance=math.hypot(dx,dy)
    grid_bearing=math.degrees(math.atan2(dx,dy)) % 360
    rows.append({'name':name,'source':url,'lon_lat':[lon,lat],
                 'unreal_xy_cm':[round(dx*100,2),round(-dy*100,2)],
                 'geodesic_distance_m':round(distance,2),'true_bearing_deg':round(azimuth%360,3),
                 'grid_distance_m':round(grid_distance,2),'grid_bearing_deg':round(grid_bearing,3)})
report={'origin_lon_lat':origin,'crs':'EPSG:6634','coordinate_convention':'UE X east, Y south, centimetres',
        'limitations':'Approximate cross-datum transformation; grid and true bearings differ by grid convergence. No surveyed elevation or rendered-asset validation.',
        'points':rows}
out=root/'reports/local/control-points.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
