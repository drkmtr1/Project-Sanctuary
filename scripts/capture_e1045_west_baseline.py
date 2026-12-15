"""Capture the western turn without the E1045 restoration."""
from pathlib import Path
path=Path(__file__).with_name('capture_continuous_shore_views.py')
source=path.read_text(encoding='utf-8')
old="[('west',63600,11425),('center',82500,19925),('east',108150,36525)]"
assert old in source
source=source.replace(old,"[('end',-5500,111000),('mid',0,111000),('east',20000,111000)]").replace('yaw=-90','yaw=90').replace('continuous-view-','e1045-west-baseline-').replace('continuous-views-pose.json','e1045-west-baseline-pose.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
