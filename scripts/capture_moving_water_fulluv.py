"""Repeat moving-water viewport captures with full-precision UVs."""
from pathlib import Path
path=Path(__file__).with_name('capture_moving_water_game.py')
source=path.read_text(encoding='utf-8').replace("f'reports/local/moving-water-", "f'reports/local/moving-water-fulluv-")
exec(compile(source,str(path),'exec'))
