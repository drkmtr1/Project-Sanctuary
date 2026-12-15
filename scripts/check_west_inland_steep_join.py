"""Sample the remaining steep inland join in the west trial."""
from pathlib import Path
path=Path(__file__).with_name('check_west_inland_coverage.py')
source=path.read_text(encoding='utf-8')
old="[('east-end',-5500,111000,0,1),('middle',-15000,111000,0,1),('west',-40000,111000,0,1),('north-source-edge',-99000,-59000,0,-1)]"
assert old in source
source=source.replace(old,"[('steep-join',-14840,111500,0,1)]").replace('west-inland-frame-walk.json','west-inland-steep-join-frame-walk.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
