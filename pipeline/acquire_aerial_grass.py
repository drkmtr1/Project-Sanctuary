"""Acquire CC0 Poly Haven aerial grass/rock maps for provisional terrain shading."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/raw/polyhaven_aerial_grass_rock'
OUT.mkdir(parents=True,exist_ok=True)
manifest=OUT/'manifest.json'
if manifest.exists():raise FileExistsError('Refusing to overwrite manifest')
def fetch(url, timeout):
 return urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (Project Sanctuary asset acquisition)'}), timeout=timeout)
with fetch('https://api.polyhaven.com/files/aerial_grass_rock',30) as r: files=json.load(r)
records=[]
for name in ('Diffuse','nor_dx','Rough'):
 item=files[name]['2k']['jpg']; path=OUT/Path(item['url']).name
 if path.exists():raise FileExistsError(f'Refusing to overwrite {path}')
 with fetch(item['url'],120) as r: data=r.read()
 if hashlib.md5(data).hexdigest()!=item['md5']:raise ValueError(f'Checksum mismatch: {name}')
 path.write_bytes(data);records.append({'name':name,'url':item['url'],'md5':item['md5'],'sha256':hashlib.sha256(data).hexdigest()})
manifest.write_text(json.dumps({'asset':'https://polyhaven.com/a/aerial_grass_rock','author':'Rob Tuytel','license':'CC0','approximate_repeat_width_m':15,'files':records},indent=2)+'\n',encoding='utf-8')
print(json.dumps(records,indent=2))
