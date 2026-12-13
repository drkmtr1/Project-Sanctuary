"""Acquire one public OSM park boundary without personal contributor metadata.

OSM data is ODbL; attribution and potential derivative-database obligations
must be assessed before distributing output derived from this geometry.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from shapely.geometry import Polygon, mapping

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://api.openstreetmap.org/api/0.6/way/239951595/full'
out = ROOT / 'data/raw/osm_kailua_park'
out.mkdir(parents=True, exist_ok=True)
target = out / 'park-boundary.geojson'
if target.exists():
    raise RuntimeError('Refusing to overwrite existing park boundary')
with urlopen(Request(URL, headers={'User-Agent': 'ProjectSanctuary-local-geospatial-preview/1.0'}), timeout=30) as response:
    raw = response.read()
doc = ET.fromstring(raw)
way = doc.find("way[@id='239951595']")
if way is None:
    raise RuntimeError('Expected park way not found')
tags = {item.get('k'): item.get('v') for item in way.findall('tag')}
if tags.get('name') != 'Kailua Beach Park' or tags.get('leisure') != 'park':
    raise RuntimeError('Unexpected park attributes')
nodes = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in doc.findall('node')}
coordinates = [nodes[node.get('ref')] for node in way.findall('nd')]
polygon = Polygon(coordinates)
if not polygon.is_valid or polygon.is_empty or coordinates[0] != coordinates[-1]:
    raise RuntimeError('Park boundary is not a valid closed polygon')
feature = {'type': 'Feature', 'properties': {'name': tags['name'], 'leisure': tags['leisure'],
           'operator': tags.get('operator'), 'osm_way_id': '239951595', 'license': 'ODbL-1.0'},
           'geometry': mapping(polygon)}
target.write_text(json.dumps(feature, indent=2) + '\n', encoding='utf-8')
metadata = {'source': URL, 'retrieved_utc': datetime.now(timezone.utc).isoformat(),
            'source_sha256': hashlib.sha256(raw).hexdigest(), 'node_count': len(nodes),
            'license': 'https://www.openstreetmap.org/copyright',
            'limitations': 'Crowdsourced boundary, not a surveyed legal boundary or guarantee of public access; contributor metadata and unrelated tags are intentionally not retained.'}
(out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
print(json.dumps(metadata, indent=2))
