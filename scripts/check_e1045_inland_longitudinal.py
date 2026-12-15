"""Sample inland sections of the restored E1045 source-supported strip."""
from pathlib import Path
path=Path(__file__).with_name('check_e1045_inland_paired_walk.py')
source=path.read_text(encoding='utf-8')
old="[('inland',104500,34000,0,1),('across',103800,35000,1,0),('east-inland',105300,34400,0,1)]"
assert old in source
source=source.replace(old,"[('n400',104500,40000,0,1,1500),('n600',104500,60000,0,1,1500),('n900',104500,90000,0,1,4900),('n1080',104500,108000,0,1,13300)]")
source=source.replace('for name,x,y,dx,dy in','for name,x,y,dx,dy,z in').replace('Vector({x},{y},500)','Vector({x},{y},{z})').replace('e1045-paired-frame-walk.json','e1045-paired-longitudinal-v2-frame-walk.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
