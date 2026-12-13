"""Set small native Gerstner waves in the checked disposable scene."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute('import runpy; runpy.run_path('+repr(str(ROOT/'unreal/tune_native_waves_trial.py'))+')')
print((ROOT/'reports/local/native-ocean-small-waves.json').read_text())
