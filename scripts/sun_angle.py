"""Install or verify the artistic sun angle in a checked local editor."""
import argparse
from pathlib import Path
parser=argparse.ArgumentParser(); parser.add_argument('--project',required=True); parser.add_argument('--install',action='store_true'); args=parser.parse_args()
root=Path(__file__).resolve().parents[1]; project=(root/args.project).resolve()
if project!=(root/'unreal/Sanctuary/Sanctuary.uproject').resolve() and not project.is_relative_to(root/'.local'): raise ValueError('Unexpected project')
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'",'Path('+repr(str(project))+')'))
execute('import runpy,sys; sys.argv='+repr(['sun_angle.py']+(['--install'] if args.install else []))+'; runpy.run_path('+repr(str(ROOT/'unreal/sun_angle.py'))+')')
print('Sun angle', 'installed' if args.install else 'verified',project)
