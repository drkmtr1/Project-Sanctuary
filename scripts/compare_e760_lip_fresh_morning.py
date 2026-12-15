"""Run the pre-play lip comparison in the morning map."""
from pathlib import Path

path=Path(__file__).with_name('compare_e760_lip_fresh_play.py')
source=path.read_text(encoding='utf-8').replace('L_BeachPreview','L_BeachMorning').replace('e760-lip-fresh-','e760-lip-fresh-morning-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
