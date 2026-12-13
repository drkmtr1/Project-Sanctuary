"""Create and save the second illustrative coastal tree's local assets."""
from pathlib import Path
import unreal

def create_island_tree_02(root):
    root=Path(root); project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
    if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'): raise RuntimeError('Unexpected project')
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); folder='/Game/ThirdPartyLocal/PolyHaven/IslandTree02'
    if assets.does_directory_exist(folder): raise RuntimeError('Refusing to overwrite existing tree assets')
    path=root/'unreal/test_island_tree.py'; source=path.read_text(encoding='utf-8')
    source=source.replace("if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root / '.local'):","if False:")
    source=source.replace('IslandTree02Trial','IslandTree02').replace('SM_IslandTree02_Trial','SM_IslandTree02').replace('island_tree_02_lod1.fbx','island_tree_02_simplified.fbx')
    marker='actor = actors.spawn_actor_from_class(unreal.StaticMeshActor'
    if marker not in source: raise RuntimeError('Tree importer changed unexpectedly')
    exec(compile(source.split(marker,1)[0],str(path),'exec'),{'__file__':str(path)})
    if not assets.save_directory(folder,only_if_is_dirty=False,recursive=True): raise RuntimeError('Could not save tree assets')
    print('ISLAND_TREE_02_ASSETS_SAVED',folder)
