"""Estimate the fixed early-morning light direction using NOAA's equations.

This is an illustrative static sun, with no atmospheric refraction correction.
"""
from datetime import datetime
import json
import math
from pathlib import Path
from pyproj import Proj

ROOT=Path(__file__).resolve().parents[1]
lon,lat_deg=json.loads((ROOT/'config/aoi.json').read_text())['origin_lon_lat']
d=datetime(2026,6,21,6,30);hour=d.hour+d.minute/60;lat=math.radians(lat_deg)
gamma=2*math.pi/365*(d.timetuple().tm_yday-1+(hour-12)/24)
eq=229.18*(.000075+.001868*math.cos(gamma)-.032077*math.sin(gamma)-.014615*math.cos(2*gamma)-.040849*math.sin(2*gamma))
dec=.006918-.399912*math.cos(gamma)+.070257*math.sin(gamma)-.006758*math.cos(2*gamma)+.000907*math.sin(2*gamma)-.002697*math.cos(3*gamma)+.00148*math.sin(3*gamma)
ha=math.radians((hour*60+eq+4*lon-60*(-10))/4-180)
zen=math.acos(math.sin(lat)*math.sin(dec)+math.cos(lat)*math.cos(dec)*math.cos(ha))
alt=90-math.degrees(zen)
az=(math.degrees(math.atan2(math.sin(ha),math.cos(ha)*math.sin(lat)-math.tan(dec)*math.cos(lat)))+180)%360
convergence=Proj('EPSG:6634').get_factors(lon,lat_deg).meridian_convergence
grid_az=(az-convergence)%360
result={'local_datetime':'2026-06-21 06:30:00 Pacific/Honolulu','lon_lat':[lon,lat_deg],
        'altitude_deg':round(alt,4),'true_azimuth_deg':round(az,4),'grid_convergence_deg':round(convergence,4),
        'unreal_directional_light_pitch_deg':round(-alt,4),'unreal_directional_light_yaw_deg':round((grid_az+90)%360,4),
        'source':'https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF',
        'limitations':'Approximate NOAA equations, no refraction or terrain horizon; static artistic lighting, not weather reconstruction.'}
out=ROOT/'reports/local/solar-preset.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,indent=2))
