"""Export a disposable +1.5 cm adjustment to the existing local water rise.

The adjustment is artistic, not a tide or vertical datum conversion.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / 'pipeline/build_local_water_rise_experiment.py'
source = path.read_text(encoding='utf-8')
if source.count('water_local_rise.fbx') != 1 or source.count('0.05 if 120 <= x') != 1:
    raise RuntimeError('Unexpected source water builder')
source = source.replace('water_local_rise.fbx', 'water_patch_raise_trial.fbx')
source = source.replace('0.05 if 120 <= x', '0.065 if 120 <= x')
exec(compile(source, str(path), 'exec'), {'__file__': str(path)})
