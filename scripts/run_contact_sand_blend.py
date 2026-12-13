"""Create the opaque terrain-textured trial in the checked disposable editor."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute('import runpy; runpy.run_path('+repr(str(ROOT/'unreal/test_contact_sand_blend.py'))+')')
print('Opaque contact trial created')
