from pathlib import Path
import sys
p=Path(__file__).with_name('check_rebuild13_controls.py');s=p.read_text(encoding='utf-8').replace('RebuildCheck13','RebuildCheck34');sys.argv=[str(p),'--report','reports/local/shallow-waterguided-rebuild34-controls.json'];exec(compile(s,str(p),'exec'))
