"""Place three illustrative trees from the separate dense-grove candidate set."""
from pathlib import Path
source=Path(__file__).with_name('place_coastal_grove.py').read_text(encoding='utf-8')
old='PLACEMENTS=((1,8,1.5),(2,11,1.3),(1,16,1.5))'
if old not in source: raise RuntimeError('Unexpected grove source')
source=source.replace(old,'PLACEMENTS=((2,1,1.0),(2,5,1.0),(1,6,1.25))')
source=source.replace('park_palms_experiment/placements.json','park_grove_dense_experiment/placements.json')
source=source.replace('Grove coastal tree ', 'Park cluster tree ').replace('Grove coastal trunk ', 'Park cluster trunk ')
source=source.replace('place_coastal_grove','place_park_tree_cluster').replace('COASTAL_GROVE_PLACED','PARK_TREE_CLUSTER_PLACED')
exec(compile(source,str(Path(__file__).with_name('place_coastal_grove.py')),'exec'))
