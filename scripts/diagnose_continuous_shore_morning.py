"""Repeat the E760 material/shadow comparison in the morning map."""
from pathlib import Path

path=Path(__file__).with_name('diagnose_continuous_shore_material.py')
source=path.read_text(encoding='utf-8').replace('L_BeachPreview','L_BeachMorning').replace('continuous-material-','continuous-morning-material-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
