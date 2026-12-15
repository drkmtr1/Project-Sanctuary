"""Compare the coordinated regrade in fresh morning play sessions."""
from pathlib import Path
path=Path(__file__).with_name('compare_e760_lip_fresh_play.py')
source=path.read_text(encoding='utf-8').replace('Trial_E760InlandLipDeep','Trial_CoastLipsCombined').replace('L_BeachPreview','L_BeachMorning').replace('e760-lip-fresh-','coast-combined-morning-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
