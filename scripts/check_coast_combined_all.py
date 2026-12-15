"""Check five coast crossings using the coordinated regrade."""
from pathlib import Path
import sys
path=Path(__file__).with_name('check_e760_lip_walk.py')
source=path.read_text(encoding='utf-8').replace('Trial_E760InlandLipDeep','Trial_CoastLipsCombined').replace('e760-lip-frame-walk.json','coast-combined-lips-frame-walk.json')
sys.argv=[str(path)]
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
