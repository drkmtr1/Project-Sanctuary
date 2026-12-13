"""Capture the contour-guarded contact trial in actual PIE views."""
from pathlib import Path
source=Path(__file__).with_name('capture_contact_mask_game.py').read_text(encoding='utf-8')
source=source.replace("materials={'baseline':'M_ArtisticFoam_Provisional','control':'M_ContactMask_Control','trial':'M_ContactMask_Trial'}", "materials={'guarded':'M_ContactMask_ContourTrial'}")
exec(compile(source,str(Path(__file__).with_name('capture_contact_mask_game.py')),'exec'))
