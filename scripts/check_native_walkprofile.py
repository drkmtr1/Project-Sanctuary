"""Verify the native-ocean automated profiling character in isolated PIE."""
from pathlib import Path
path=Path(__file__).with_name('check_walk_profile.py')
source=path.read_text(encoding='utf-8').replace('WalkProfileV28','NativeOceanWalkProfile').replace('walkprofile-v28','native-ocean-walkprofile')
exec(compile(source,str(path),'exec'),{'__file__':str(path)})
