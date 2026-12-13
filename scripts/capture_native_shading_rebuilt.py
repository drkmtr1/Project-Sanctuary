"""Repeat the shading-model diagnostic after native ocean rebuild."""
from pathlib import Path
path=Path(__file__).with_name('capture_native_shading_model.py')
source=path.read_text(encoding='utf-8').replace('native-ocean-shading-', 'native-ocean-rebuilt-shading-')
exec(compile(source,str(path),'exec'))
