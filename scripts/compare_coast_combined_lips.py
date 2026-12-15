"""Fresh-play E760 comparison for the coordinated coast regrade."""
from pathlib import Path
path=Path(__file__).with_name('compare_coast_walkable_lips.py')
source=path.read_text(encoding='utf-8').replace('Trial_CoastWalkableLips','Trial_CoastLipsCombined').replace('coast-lips-fresh-','coast-combined-fresh-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
