from pathlib import Path
p=Path(__file__).with_name('capture_native_ocean_saved.py');s=p.read_text(encoding='utf-8-sig').replace('RebuildCheck29','RebuildCheck34').replace('native-ocean-saved-','shallow-waterguided-rebuild34-');exec(compile(s,str(p),'exec'))
