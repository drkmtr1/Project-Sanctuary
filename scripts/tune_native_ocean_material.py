"""Create a stock native-ocean appearance variant in the isolated editor."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute('import runpy; runpy.run_path('+repr(str(ROOT/'unreal/tune_native_ocean_material.py'))+')')
print('Created disposable native ocean material variant')
