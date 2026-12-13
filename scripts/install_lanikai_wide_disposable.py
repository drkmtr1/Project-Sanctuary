"""Save the wide floor to both maps of RebuildCheck35 only, for reload testing."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck35'))
code='''
import unreal,runpy
from pathlib import Path
root=Path(ROOT)
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/RebuildCheck35').resolve():raise RuntimeError('Expected disposable project')
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
install=runpy.run_path(str(root/'unreal/install_lanikai_wide_floor_trial.py'))['install_lanikai_wide_floor_trial']
meshes=None
for name in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Could not load '+name)
 result=install(meshes);meshes=result['meshes']
 for mesh in meshes.values():
  if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Asset save failed')
 if not levels.save_current_level():raise RuntimeError('Map save failed '+name)
 print('SAVED_TRIAL_MAP',name)
'''.replace('ROOT',repr(str(ROOT)))
execute(code)
print('Saved both disposable trial maps')
