"""Acquire Poly Haven's CC0 Leafy Grass 2K maps for a local surface trial."""
from hashlib import md5, sha256
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

root=Path(__file__).resolve().parents[1]
out=root/'data/raw/polyhaven_leafy_grass'
manifest=out/'manifest.json'
if manifest.exists(): raise FileExistsError('Refusing to overwrite manifest')
def fetch(url):
    if urlparse(url).hostname not in ('api.polyhaven.com','dl.polyhaven.org'):
        raise ValueError('Unexpected host')
    return urlopen(Request(url,headers={'User-Agent':'Project Sanctuary asset acquisition'}),timeout=120)
with fetch('https://api.polyhaven.com/files/leafy_grass') as response: files=json.load(response)
items=[(name,files[name]['2k']['jpg']) for name in ('Diffuse','nor_dx','Rough')]
out.mkdir(parents=True,exist_ok=True)
records=[]
for name,item in items:
    target=out/Path(urlparse(item['url']).path).name
    if target.exists(): raise FileExistsError('Refusing to overwrite '+str(target))
    with fetch(item['url']) as response: data=response.read()
    if len(data)!=item['size'] or md5(data).hexdigest()!=item['md5']: raise ValueError('Checksum mismatch: '+name)
    target.write_bytes(data)
    records.append({'name':name,'path':target.name,'url':item['url'],'size':len(data),'md5':item['md5'],'sha256':sha256(data).hexdigest()})
manifest.write_text(json.dumps({'asset':'https://polyhaven.com/a/leafy_grass','author':'Charlotte Baglioni','license':'CC0 1.0','scale_m':2,
    'files':records,'limitation':'Illustrative grass texture; not a verified local surface.'},indent=2)+'\n',encoding='utf-8')
print('Acquired',len(records),'verified maps.')
