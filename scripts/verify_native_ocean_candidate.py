"""Verify saved native-ocean candidate in the checked disposable editor."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute('import runpy; runpy.run_path('+repr(str(ROOT/'unreal/verify_native_ocean_candidate.py'))+')')
print((ROOT/'reports/local/native-ocean-candidate-reload.json').read_text())
