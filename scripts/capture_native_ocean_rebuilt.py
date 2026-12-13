"""Capture native ocean after rebuilding its expanded zone."""
from pathlib import Path
path=Path(__file__).with_name('capture_native_ocean_expanded.py')
source=path.read_text(encoding='utf-8').replace('native-ocean-expanded-', 'native-ocean-rebuilt-')
exec(compile(source,str(path),'exec'))
