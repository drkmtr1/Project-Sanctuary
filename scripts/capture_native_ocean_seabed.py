"""Capture the expanded ocean with the source-supported seabed trial."""
from pathlib import Path
path=Path(__file__).with_name('capture_native_ocean_expanded.py')
source=path.read_text(encoding='utf-8').replace('native-ocean-expanded-', 'native-ocean-seabed-')
exec(compile(source,str(path),'exec'))
