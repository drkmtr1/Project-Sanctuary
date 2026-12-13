"""Capture native ocean using its temporary appearance variant."""
from pathlib import Path
path=Path(__file__).with_name('capture_native_ocean_trial.py')
source=path.read_text(encoding='utf-8').replace('native-ocean-no-terrain-', 'native-ocean-tuned-')
exec(compile(source,str(path),'exec'))
