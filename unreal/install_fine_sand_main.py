"""Apply tested fine-sand settings to the backed-up local main materials."""
from pathlib import Path
import runpy,unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'unreal/Sanctuary').resolve():raise RuntimeError('Unexpected project')
backup=root/'.local/fine-sand-main-backup-20261213'
if not all((backup/n).is_file() for n in ('M_ParkLawn.uasset','M_Sand03_Approx.uasset')):raise RuntimeError('Missing material backups')
a=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);m=a.load_asset('/Game/GeneratedLocal/Materials/M_ParkLawn');s=a.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx')
if not m or not s:raise RuntimeError('Missing material')
refine=runpy.run_path(str(root/'unreal/refine_fine_sand.py'))['refine_fine_sand']
refine(m,True);refine(s,False)
for mat in (m,s):
 if not a.save_loaded_asset(mat,False):raise RuntimeError('Could not save '+mat.get_name())
print('MAIN_FINE_SAND_MATERIALS_SAVED')
