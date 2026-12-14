"""Run the low-steepness installer in the disposable editor."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/install_low_steepness_copy.py'))+')')
print('LOW_STEEPNESS_INSTALLED_IN_COPY')
