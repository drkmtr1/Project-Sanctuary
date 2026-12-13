"""Verify the water patch mesh and unchanged water settings in both maps."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / 'unreal/verify_local_water_rise.py'
source = path.read_text(encoding='utf-8')
source = source.replace('SM_ArtisticWater_LocalRise.', 'SM_ArtisticWater_PatchRaise.')
source = source.replace('local-water-rise-', 'water-patch-raise-')
exec(compile(source, str(path), 'exec'), {'__file__': str(path)})
