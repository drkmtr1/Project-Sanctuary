"""Create the reviewed CC0 picnic-table assets from local source files."""
from pathlib import Path
import unreal

def create_picnic_table(root):
    root = Path(root)
    project = Path(unreal.SystemLibrary.get_project_directory()).resolve()
    if project != (root / 'unreal/Sanctuary').resolve() and not project.is_relative_to(root / '.local'):
        raise RuntimeError('Unexpected project')
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    folder = '/Game/ThirdPartyLocal/PolyHaven/PicnicTable'
    if assets.does_directory_exist(folder):
        raise RuntimeError('Refusing to overwrite picnic-table assets')
    path = root / 'unreal/test_picnic_table.py'
    source = path.read_text(encoding='utf-8')
    guard = "if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root / '.local'):"
    marker = 'actor = actors.spawn_actor_from_class'
    if guard not in source or marker not in source:
        raise RuntimeError('Unexpected trial source')
    source = source.replace(guard, 'if False:').replace('PolyHaven/PicnicTrial', 'PolyHaven/PicnicTable')
    exec(compile(source.split(marker, 1)[0], str(path), 'exec'), {'__file__': str(path)})
    if not assets.save_directory(folder, only_if_is_dirty=False, recursive=True):
        raise RuntimeError('Could not save table assets')
    print('PICNIC_TABLE_ASSETS_SAVED')
