"""Generate the existing bounded auto-walk graph for a disposable v36 copy."""
from pathlib import Path

path = Path(__file__).with_name('create_walk_profile_dsl.py')
source = path.read_text(encoding='utf-8').replace('walk-profile-v28-character.dsl', 'walk-profile-v36-character.dsl')
exec(compile(source, str(path), 'exec'), {'__file__': str(path)})
