"""Prepare approximate camera parameters for two public CC BY-SA photographs.

Magnetic headings use IGRF-14, not direct compass validation. Photographic
cropping, tilt, GPS accuracy, elevation and model datums remain uncertain.
"""
from datetime import datetime
import json
import math
from pathlib import Path

import numpy as np
import ppigrf
from pyproj import Proj, Transformer

ROOT=Path(__file__).resolve().parents[1]
origin=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
transform=Transformer.from_crs(4326,6634,always_xy=True)
e0,n0=transform.transform(*origin)
projection=Proj('EPSG:6634')
date=datetime(2011,8,28)
photos=[
 {'name':'Kailua lifeguard post','url':'https://commons.wikimedia.org/wiki/File:Hawaii_Lifeguard_Post.JPG',
  'sha256':'a5ac918863c2e04fe7fea4fd0b9fe30411bdf047119a6358d1e2213e0aca6e9d',
  'lon':-157.72619,'lat':21.39751472,'magnetic_heading_deg':284.0,'focal_mm':9.24,'dem_m_navd88':3.25,'aspect':[4,3]},
 {'name':'The Moks from Lanikai','url':'https://commons.wikimedia.org/wiki/File:The_Moks_from_Lanikai.JPG',
  'sha256':'38d304db4531b16cccab8f021f994649e05808ea4b03cd8565aaf56b4c14b00f',
  'lon':-157.715715,'lat':21.393343,'magnetic_heading_deg':85.5,'focal_mm':9.87,'dem_m_navd88':2.10,'aspect':[2000,1133]},
]
for photo in photos:
 east,north,_=ppigrf.igrf(photo['lon'],photo['lat'],0,date)
 declination=float(np.degrees(np.arctan2(east,north))[0])
 convergence=projection.get_factors(photo['lon'],photo['lat']).meridian_convergence
 true=(photo['magnetic_heading_deg']+declination)%360
 grid=(true-convergence)%360
 yaw=(grid-90+180)%360-180
 e,n=transform.transform(photo['lon'],photo['lat'])
 # Manufacturer gives 4.25–42.5 mm as 25–250 mm equivalent for still images.
 equivalent=photo['focal_mm']*25/4.25
 fov=math.degrees(2*math.atan(36/(2*equivalent)))
 photo.update({'declination_igrf14_deg':round(declination,4),'grid_convergence_deg':round(convergence,4),
               'true_heading_approx_deg':round(true,4),'grid_heading_approx_deg':round(grid,4),
               'unreal_yaw_approx_deg':round(yaw,4),'unreal_xy_cm':[round((e-e0)*100),round((n0-n)*100)],
               'unreal_camera_z_cm_assuming_1_65m_height':round((photo['dem_m_navd88']+1.65)*100),
               'estimated_horizontal_fov_deg':round(fov,3)})
report={'photographer':'Cristo Vlahos','license':'CC BY-SA 3.0','date':'2011-08-28',
 'declination_method':'ppigrf 2.1.0, IGRF-14, geodetic location at 0 km altitude; east declination added to magnetic heading',
 'fov_method':'Sony DSC-HX5V manufacturer still-image 4.25–42.5 mm / 25–250 mm equivalent; assumes uncropped perspective',
 'manufacturer_source':'https://www.sony.com.au/electronics/support/compact-cameras-dschx-series/dsc-hx5v/specifications',
 'limitations':'GPS accuracy, compass calibration, photo crop, camera tilt and exact height unknown; approximate cross-datum transform and DEM heights. Not a survey.',
 'photos':photos}
out=ROOT/'reports/local/reference-viewpoints.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
