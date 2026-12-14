"""Run the backed-up E121 terrain installer in an explicitly selected editor."""
import argparse
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--project',required=True);args=parser.parse_args()
root=Path(__file__).resolve().parents[1];project=(root/args.project).resolve()
allowed={(root/'unreal/Sanctuary/Sanctuary.uproject').resolve(),(root/'.local/ProductionCheckE462/Sanctuary.uproject').resolve()}
if project not in allowed:raise ValueError('Unexpected project')
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'",'Path('+repr(str(project))+')'))
execute('import runpy;runpy.run_path('+repr(str(ROOT/'unreal/install_e121_joined.py'))+');print("E121_JOINED_INSTALL_COMPLETE")');print('E121_JOINED_INSTALLED',project)
