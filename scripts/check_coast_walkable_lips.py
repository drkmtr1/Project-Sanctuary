"""Check the target crossing using the procedural coast regrade."""
from pathlib import Path
import sys

path=Path(__file__).with_name('check_e760_lip_walk.py')
source=path.read_text(encoding='utf-8').replace('Trial_E760InlandLipDeep','Trial_CoastWalkableLips').replace('e760-lip-local-frame-walk.json','coast-walkable-lips-local-frame-walk.json').replace('e760-lip-frame-walk.json','coast-walkable-lips-frame-walk.json')
sys.argv=[str(path),'--local']
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
