"""Verify the v36 disposable character advances and is grounded in PIE."""
from pathlib import Path

path = Path(__file__).with_name('check_walk_profile.py')
source = path.read_text(encoding='utf-8').replace('WalkProfileV28', 'WalkProfileV36').replace('walkprofile-v28', 'walkprofile-v36')
exec(compile(source, str(path), 'exec'), {'__file__': str(path)})
