"""Place a second illustrative tree with an approximate trunk collider."""
from pathlib import Path
import unreal

def place_island_tree_02(root):
    root=Path(root); path=root/'unreal/place_island_tree_01.py'; source=path.read_text(encoding='utf-8')
    replacements={'place_island_tree_01':'place_island_tree_02','IslandTree01/SM_IslandTree01':'IslandTree02/SM_IslandTree02',"['placements'][1]":"['placements'][5]",'Illustrative coastal broadleaf tree':'Illustrative coastal broadleaf tree 02','Illustrative coastal broadleaf trunk':'Illustrative coastal broadleaf trunk 02'}
    for old,new in replacements.items():
        if old not in source: raise RuntimeError('Expected tree-placement text missing: '+old)
        source=source.replace(old,new)
    scope={'__file__':str(path)}; exec(compile(source,str(path),'exec'),scope); scope['place_island_tree_02'](root)
