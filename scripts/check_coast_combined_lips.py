"""Check the target crossing with the coordinated coast regrade."""
from pathlib import Path
path=Path(__file__).with_name('check_coast_walkable_lips.py')
source=path.read_text(encoding='utf-8').replace('Trial_CoastWalkableLips','Trial_CoastLipsCombined').replace('coast-walkable-lips-','coast-combined-lips-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
