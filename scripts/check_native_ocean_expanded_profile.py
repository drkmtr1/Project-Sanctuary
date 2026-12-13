"""Repeat the PIE walk/profile with the expanded zone and seabed trial."""
from pathlib import Path
path=Path(__file__).with_name('check_native_ocean_walk_profile.py')
source=path.read_text(encoding='utf-8').replace('native-ocean-pie-walk-profile.json','native-ocean-expanded-seabed-pie-profile.json').replace('native-ocean-walk-end.png','native-ocean-expanded-seabed-walk-end.png')
exec(compile(source,str(path),'exec'))
