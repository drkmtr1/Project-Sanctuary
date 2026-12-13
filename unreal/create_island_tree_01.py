"""Create the locally sourced illustrative coastal tree assets reproducibly."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'): raise RuntimeError('Unexpected project')
folder='/Game/ThirdPartyLocal/PolyHaven/IslandTree01'
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
if assets.does_directory_exist(folder): raise RuntimeError('Refusing to overwrite existing tree assets')
source=(root/'unreal/test_island_tree.py').read_text(encoding='utf-8')
source=source.replace("if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root / '.local'):","if False:")
source=source.replace('IslandTree02Trial','IslandTree01').replace('SM_IslandTree02_Trial','SM_IslandTree01').replace('island_tree_02','island_tree_01').replace('island_tree_01_lod1.fbx','island_tree_01_simplified.fbx')
marker='actor = actors.spawn_actor_from_class(unreal.StaticMeshActor'
if marker not in source: raise RuntimeError('Tree importer changed unexpectedly')
exec(compile(source.split(marker,1)[0],str(root/'unreal/test_island_tree.py'),'exec'),{'__file__':str(root/'unreal/test_island_tree.py')})
if not assets.save_directory(folder,only_if_is_dirty=False,recursive=True): raise RuntimeError('Could not save tree assets')
print('ISLAND_TREE_01_ASSETS_SAVED',folder)
