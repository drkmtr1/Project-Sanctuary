"""Build the disposable water contact materials in the checked editor."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('import runpy; runpy.run_path('+repr(str(ROOT/'unreal/test_contact_mask_trial.py'))+')')
print('Disposable contact materials created')
