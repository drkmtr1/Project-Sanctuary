"""Choose sparse illustrative palms inside a public park and mapped canopy.

Candidates are deterministic, not mapped trees or identified species. The
OSM boundary is crowdsourced; C-CAP 2021 is a dated canopy classification.
The local result is experimental and may not be redistributed without review.
"""
import argparse
from contextlib import ExitStack
import json
import math
from pathlib import Path
import random

import rasterio
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point, shape

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--shrubs', action='store_true', help='Select mapped shrub-class candidates for a separate visual test')
args = parser.parse_args()
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
project = Transformer.from_crs(4326, 6634, always_xy=True)
e0, n0 = project.transform(*origin)
boundary = shape(json.loads((ROOT / 'data/raw/osm_kailua_park/park-boundary.geojson').read_text())['geometry'])
park = shapely.transform(boundary, project.transform, interleaved=False).buffer(-8)
if park.is_empty:
    raise RuntimeError('Park interior vanished after boundary buffer')
samples = json.loads((ROOT / 'config/park_route_samples.json').read_text())['samples']
route = LineString([(e0 + 190, n0)] + [(e0 + p['x']/100, n0 - p['y']/100) for p in samples])
manifest = json.loads((ROOT / 'data/raw/noaa_10335/subset-manifest.json').read_text())
randomizer = random.Random(20261212 if args.shrubs else 20261211)
candidates = []
with ExitStack() as stack:
    canopy = stack.enter_context(rasterio.open(ROOT / 'data/raw/noaa_ccap_2021/kailua_canopy_window.tif'))
    water = stack.enter_context(rasterio.open(ROOT / 'data/raw/noaa_ccap_2021/water/kailua_water_window.tif'))
    canopy_transform = Transformer.from_crs(6634, canopy.crs, always_xy=True)
    water_transform = Transformer.from_crs(6634, water.crs, always_xy=True)
    dem = [stack.enter_context(rasterio.open(ROOT / tile['path'])) for tile in manifest['tiles']]
    minx, miny, maxx, maxy = park.bounds
    for x in range(math.floor(minx/10)*10, math.ceil(maxx/10)*10, 10):
        for y in range(math.floor(miny/10)*10, math.ceil(maxy/10)*10, 10):
            point = Point(x, y)
            if not park.contains(point) or route.distance(point) < 10:
                continue
            cx, cy = canopy_transform.transform(x, y)
            wx, wy = water_transform.transform(x, y)
            if int(next(canopy.sample([(cx, cy)]))[0]) != (2 if args.shrubs else 1) or int(next(water.sample([(wx, wy)]))[0]) != 0:
                continue
            z = None
            for ds in dem:
                if ds.bounds.left <= x <= ds.bounds.right and ds.bounds.bottom <= y <= ds.bounds.top:
                    value = float(next(ds.sample([(x, y)]))[0])
                    if value != ds.nodata and math.isfinite(value):
                        z = value
                    break
            if z is not None and z > .5:
                candidates.append((x, y, z))
randomizer.shuffle(candidates)
selected = []
existing = [(e0+55, n0+60), (e0+20, n0+40), (e0+40, n0+80)]
for x, y, z in candidates:
    if any(math.hypot(x-a, y-b) < (8 if args.shrubs else 16) for a, b in existing + [(p[0], p[1]) for p in selected]):
        continue
    selected.append((x, y, z, randomizer.randrange(360), round(randomizer.uniform(.8, 1.1), 2)))
    if len(selected) == (24 if args.shrubs else 18):
        break
if len(selected) < 5:
    raise RuntimeError('Too few supported candidates for the visual experiment')
placements = [{'x_cm': round((x-e0)*100), 'y_cm': round((n0-y)*100), 'z_cm': round(z*100),
               'yaw_deg': yaw, 'scale': scale} for x, y, z, yaw, scale in selected]
report = {'seed': 20261212 if args.shrubs else 20261211, 'candidate_count': len(candidates), 'placements': placements,
          'method': ('10 m projected grid; 8 m inside OSM park boundary; NOAA C-CAP 2021 ' +
                     ('scrub/shrub' if args.shrubs else 'mixed forest') + ' and non-water; valid NOAA 10335 sample above 0.5 m; ' +
                     ('8 m' if args.shrubs else '16 m') + ' separation; at least 10 m from interpolated sampled PIE route.'),
          'limitations': ('Representative naupaka-like shrubs' if args.shrubs else 'Representative coconut palms') +
                         ', not mapped individual plants or identified species. OSM boundary is not surveyed or an access guarantee; route interpolation may miss movement between samples. DEM and classification dates differ. Check mesh collision, visual placement and licensing before adoption.'}
out = ROOT / ('data/derived/park_shrubs_experiment' if args.shrubs else 'data/derived/park_palms_experiment')
out.mkdir(parents=True, exist_ok=True)
(out / 'placements.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print('Candidates:', len(candidates), 'selected:', len(placements))
