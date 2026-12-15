"""Inspect the western turn of the paired inland terrain restoration."""
from pathlib import Path
import sys

path=Path(__file__).with_name('capture_e1045_inland_paired.py')
source=path.read_text(encoding='utf-8')
old="[('mouth',104500,34000),('west',103800,33800),('east',105300,34400)]"
assert old in source
source=source.replace(old,"[('end',-5500,111000),('mid',0,111000),('east',20000,111000)]").replace('e1045-paired-','e1045-west-end-').replace('Trial_E1045Paired','Trial_E1045West')
sys.argv=[str(path),'--closure']
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
