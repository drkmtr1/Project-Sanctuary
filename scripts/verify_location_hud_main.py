"""Verify saved main-project HUD in both lighting maps."""
from pathlib import Path
import sys
path=Path(__file__).with_name('verify_location_hud_trial.py')
source=path.read_text(encoding='utf-8')
source=source.replace("header.replace('RebuildCheck9','RebuildCheck36')", "header.replace(\"ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'\", \"ROOT / 'unreal/Sanctuary/Sanctuary.uproject'\")")
source=source.replace('BP_LocationHUDTrial','BP_SanctuaryLocationHUD').replace('location-hud-trial-state','location-hud-main-state').replace('location-hud{suffix}', 'location-hud-main{suffix}')
for args in (['--relocate'],['--morning']):
 sys.argv=[str(path)]+args
 exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
