"""Sample DEM coverage along two approximate routes inside the historic coast.

This is a planning diagnostic, not a navigability test or a current shoreline.
"""
import json
from contextlib import ExitStack
from pathlib import Path

import rasterio
import shapely
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely.ops import nearest_points

ROOT = Path(__file__).resolve().parents[1]
coast_source = ROOT / 'data/raw/hawaii_coastline/aoi-query.geojson'
manifest = json.loads((ROOT / 'data/raw/noaa_10335/aoi-manifest.json').read_text())
origin = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
projection = Transformer.from_crs('EPSG:4326', 'EPSG:6634', always_xy=True)
e0, n0 = projection.transform(*origin)
features = json.loads(coast_source.read_text(encoding='utf-8'))['features']
land_features = [f for f in features if f['properties'].get('isle') == 'Oahu' and f['properties'].get('water') == 0]
if len(land_features) != 1:
    raise ValueError('Expected one Oahu land polygon')
land = shapely.transform(shape(land_features[0]['geometry']), projection.transform, interleaved=False)
spawn = Point(e0 + 190, n0)
coast = land.boundary
if coast.geom_type == 'MultiLineString':
    coast = min(coast.geoms, key=lambda part: part.distance(spawn))
inland = land.buffer(-20)
if inland.is_empty:
    raise ValueError('No inland polygon after offset')
start = coast.project(spawn)
paths = {}
with ExitStack() as stack:
    datasets = [stack.enter_context(rasterio.open(ROOT / tile['path'])) for tile in manifest['tiles']]
    for direction in (-1, 1):
        samples = []
        for distance in range(0, 801, 25):
            shore = coast.interpolate((start + direction * distance) % coast.length)
            point = nearest_points(shore, inland)[1]
            elevation = None
            for ds in datasets:
                if ds.bounds.left <= point.x <= ds.bounds.right and ds.bounds.bottom <= point.y <= ds.bounds.top:
                    value = float(next(ds.sample([(point.x, point.y)]))[0])
                    if value != ds.nodata:
                        elevation = round(value, 2)
                    break
            samples.append({'distance_along_1983_coast_m': distance,
                            'unreal_xy_cm': [round((point.x-e0)*100), round((n0-point.y)*100)],
                            'noaa_elevation_m_navd88': elevation})
        paths[str(direction)] = samples
report = {'source_coast': '1983 Hawaii GIS DLG, 1:24000; not a current shoreline',
          'source_elevation': 'NOAA 10335, source cells; null denotes no data',
          'method': '25 m samples on both directions along coast, projected to nearest land buffered 20 m inward',
          'limitations': 'Approximate transformed datums. Point samples can miss gaps and may not form a walkable or accessible path.',
          'paths': paths}
out = ROOT / 'reports/local/coast-route-coverage.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
for direction, samples in paths.items():
    print(f'direction {direction}: {sum(s["noaa_elevation_m_navd88"] is None for s in samples)}/{len(samples)} no-data samples')
print(out)
