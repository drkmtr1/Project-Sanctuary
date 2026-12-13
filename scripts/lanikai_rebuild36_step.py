"""Run a saved-candidate test against the separate reconstructed project."""
from pathlib import Path
import sys
if len(sys.argv)!=2 or sys.argv[1] not in ('install','verify','routes','ends'):raise SystemExit('Choose install, verify, routes, or ends')
names={'install':'install_lanikai_wide_disposable.py','verify':'verify_lanikai_wide_reload.py','routes':'check_lanikai_wide_routes.py','ends':'check_lanikai_wide_routes.py'}
path=Path(__file__).with_name(names[sys.argv[1]])
source=path.read_text(encoding='utf-8').replace('RebuildCheck35','RebuildCheck36')
source=source.replace('lanikai-wide-reload','lanikai-wide-rebuild36-reload').replace('lanikai-wide-multiroute','lanikai-wide-rebuild36-multiroute').replace('lanikai-wide-endroutes','lanikai-wide-rebuild36-endroutes')
sys.argv=[str(path)]+(['--ends'] if sys.argv[1]=='ends' else [])
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
