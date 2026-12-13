"""Compare the provisional spawn with the 1983 State GIS coast polygon.

The result is a coarse cross-check, not a current shoreline or survey.
"""
import hashlib
import json
from pathlib import Path
from pyproj import Transformer
import shapely
from shapely.geometry import Point, shape
from shapely.ops import nearest_points

root = Path(__file__).resolve().parents[1]
source = root / 'data/raw/hawaii_coastline/aoi-query.geojson'
features = json.loads(source.read_text(encoding='utf-8'))['features']
oahu = [f for f in features if f['properties'].get('isle') == 'Oahu' and f['properties'].get('water') == 0]
if len(oahu) != 1:
    raise ValueError('Expected one Oahu land polygon in the source query')
projection = Transformer.from_crs('EPSG:4326', 'EPSG:6634', always_xy=True)
land = shapely.transform(shape(oahu[0]['geometry']), projection.transform, interleaved=False)
lon, lat = json.loads((root / 'config/aoi.json').read_text())['origin_lon_lat']
e, n = projection.transform(lon, lat)
spawn = Point(e + 190, n)
coast = nearest_points(spawn, land.boundary)[1]
result = {'source': 'https://geodata.hawaii.gov/arcgis/rest/services/Terrestrial/MapServer/3',
          'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'spawn_offset_east_m': 190, 'approx_distance_to_1983_coast_m': round(spawn.distance(coast), 2),
          'spawn_inside_land': land.contains(spawn),
          'nearest_coast_epsg6634_m': [coast.x, coast.y],
          'limitations': '1983 1:24000 DLG coastline, unvalidated datum transform; not a current surveyed waterline'}
out = root / 'reports/local/coastline-check.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2))
