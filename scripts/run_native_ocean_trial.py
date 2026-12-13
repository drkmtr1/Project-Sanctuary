"""Create an unsaved native ocean in the checked disposable editor."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('import runpy; runpy.run_path('+repr(str(ROOT/'unreal/test_native_ocean_trial.py'))+')')
print((ROOT/'reports/local/native-ocean-setup.json').read_text())
