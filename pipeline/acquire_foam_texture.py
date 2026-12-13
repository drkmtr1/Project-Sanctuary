"""Acquire one small CC0 ambientCG foam texture archive for a local trial."""
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen
import zipfile

root = Path(__file__).resolve().parents[1]
out = root/'data/raw/ambientcg_foam001'
archive = out/'Foam001_1K-JPG.zip'
manifest = out/'manifest.json'
if archive.exists() or manifest.exists():
    raise FileExistsError('Refusing to overwrite foam source')
out.mkdir(parents=True,exist_ok=True)
url = 'https://ambientcg.com/get?file=Foam001_1K-JPG.zip'
with urlopen(Request(url,headers={'User-Agent':'Project Sanctuary asset acquisition'}),timeout=120) as response:
    data = response.read(40_000_001)
if len(data)>40_000_000:
    raise ValueError('Unexpectedly large foam archive')
archive.write_bytes(data)
records = []
with zipfile.ZipFile(archive) as z:
    for item in z.infolist():
        name = Path(item.filename)
        if item.is_dir():
            continue
        if name.is_absolute() or len(name.parts)!=1 or '..' in name.parts or item.file_size>30_000_000:
            raise ValueError('Unsafe or oversized archive member')
        content = z.read(item)
        target = out/name
        if target.exists():
            raise FileExistsError('Refusing to overwrite '+str(name))
        target.write_bytes(content)
        records.append({'name':str(name),'size':len(content),'sha256':sha256(content).hexdigest()})
manifest.write_text(json.dumps({'source':'https://ambientcg.com/view?id=Foam001','download':url,
    'license':'CC0 1.0','archive_sha256':sha256(data).hexdigest(),'files':records},indent=2)+'\n',encoding='utf-8')
print('Acquired CC0 foam:',len(records),'files')
