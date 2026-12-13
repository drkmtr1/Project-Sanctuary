"""Acquire a selected CC0 Poly Haven vegetation model at 1K for local testing."""
import argparse
from hashlib import md5, sha256
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--asset', choices=('island_tree_01', 'island_tree_02', 'jacaranda_tree', 'shrub_03', 'grass_bermuda_01', 'pachira_aquatica_01', 'searsia_lucida', 'pine_tree_01', 'tree_small_02', 'wooden_picnic_table'), default='island_tree_02')
asset = parser.parse_args().asset
OUT = ROOT / ('data/raw/polyhaven_' + asset)
manifest = OUT / 'manifest.json'
if manifest.exists():
    raise FileExistsError('Refusing to overwrite existing manifest')


def fetch(url):
    if urlparse(url).hostname not in ('api.polyhaven.com', 'dl.polyhaven.org'):
        raise ValueError('Unexpected asset host')
    return urlopen(Request(url, headers={'User-Agent': 'Project Sanctuary asset acquisition'}), timeout=120)


with fetch('https://api.polyhaven.com/files/' + asset) as response:
    item = json.load(response)['blend']['1k']['blend']
files = [(asset + '_1k.blend', item)] + list(item.get('include', {}).items())
if any((OUT / name).exists() for name, _ in files):
    raise FileExistsError('Refusing to overwrite previously downloaded asset files')
records = []
for name, info in files:
    relative = Path(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Unexpected relative asset path')
    with fetch(info['url']) as response:
        data = response.read()
    if len(data) != info['size'] or md5(data).hexdigest() != info['md5']:
        raise ValueError('Asset checksum or size mismatch: ' + name)
    target = OUT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    records.append({'path': name, 'url': info['url'], 'size': len(data),
                    'md5': info['md5'], 'sha256': sha256(data).hexdigest()})
manifest.write_text(json.dumps({'asset': 'https://polyhaven.com/a/' + asset,
    'license': 'CC0 1.0', 'license_url': 'https://polyhaven.com/license', 'files': records,
    'limitations': ('Illustrative picnic table; specific design and placement are not established.' if asset == 'wooden_picnic_table' else 'Illustrative vegetation; local species and actual placement are not established.')}, indent=2) + '\n', encoding='utf-8')
print(f'Acquired {len(records)} verified files, {sum(x["size"] for x in records)} bytes.')
