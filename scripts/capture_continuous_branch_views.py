"""Inspect the known open inland branch mouth on the continuous trial."""
from pathlib import Path

path=Path(__file__).with_name('capture_continuous_shore_views.py')
source=path.read_text(encoding='utf-8')
old="[('west',63600,11425),('center',82500,19925),('east',108150,36525)]"
assert old in source
source=source.replace(old,"[('mouth',104500,34000),('west',103800,33800),('east',105300,34400)]")
source=source.replace('yaw=-90','yaw=90').replace('continuous-view-','continuous-branch-view-').replace('continuous-views-pose.json','continuous-branch-pose.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
