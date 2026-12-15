"""Compare the targeted lip crossing against the unadjusted candidate."""
from pathlib import Path

path=Path(__file__).with_name('check_continuous_shore_walk.py')
source=path.read_text(encoding='utf-8')
old="[('west',63600,11425),('west-center',77700,16500),('center',82500,19925),('east-center',95450,28975),('east',108150,36525)]"
assert old in source
source=source.replace(old,"[('lip',75510,15750)]").replace('reports/local/continuous-shore-frame-walk.json','reports/local/e760-lip-baseline-frame-walk.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
