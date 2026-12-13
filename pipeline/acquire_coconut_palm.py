"""Acquire the CC0 Nature Palm Kit and extract its verified archive locally."""
import hashlib
from pathlib import Path
from urllib.request import Request,urlopen
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/raw/freegame3d_nature_palm_kit';OUT.mkdir(parents=True,exist_ok=True)
archive=OUT/'nature-palm-kit-fbx.zip';extracted=OUT/'extracted'
url='https://3d-api.freegameui.net/files/models/nature-palm-kit/c76ea8e87886/fbx_zip.zip?dl=1'
expected='c76ea8e87886363b7e35ddbd3bed803f5b70af3f1100562aabe1e4747cacedca'
if archive.exists() or extracted.exists():raise FileExistsError('Refusing to overwrite palm kit data')
with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 (Project Sanctuary asset acquisition)'}),timeout=120) as response:data=response.read()
if hashlib.sha256(data).hexdigest()!=expected:raise ValueError('Palm archive checksum mismatch')
archive.write_bytes(data)
with ZipFile(archive) as z:
    for entry in z.infolist():
        if not (extracted/entry.filename).resolve().is_relative_to(extracted.resolve()):raise ValueError('Unsafe archive path')
    z.extractall(extracted)
print('CC0 Nature Palm Kit:',archive,'SHA256',expected)
