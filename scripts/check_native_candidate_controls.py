"""Run existing synthetic movement/L/R/Q checks in native-ocean candidate."""
from pathlib import Path
import sys
path=Path(__file__).with_name('check_rebuild13_controls.py')
source=path.read_text(encoding='utf-8').replace('RebuildCheck13','RebuildCheck29')
sys.argv=[str(path),'--report','reports/local/native-ocean-candidate-controls.json']
exec(compile(source,str(path),'exec'))
