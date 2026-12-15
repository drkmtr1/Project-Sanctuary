"""Fresh-play E760 comparison for the procedural coast regrade."""
from pathlib import Path

path=Path(__file__).with_name('compare_e760_lip_fresh_play.py')
source=path.read_text(encoding='utf-8').replace('Trial_E760InlandLipDeep','Trial_CoastWalkableLips').replace('e760-lip-fresh-','coast-lips-fresh-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
