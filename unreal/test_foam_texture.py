"""Try a rights-cleared foam opacity texture in the disposable water trial."""
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib = unreal.MaterialEditingLibrary
path = '/Game/GeneratedLocal/NOAA/T_AmbientCGFoam_Experiment'
if assets.does_asset_exist(path):
    raise RuntimeError('Refusing to overwrite foam texture')
task = unreal.AssetImportTask()
task.filename = str(root/'data/raw/ambientcg_foam001/Foam001_1K-JPG_Opacity.jpg')
task.destination_path = '/Game/GeneratedLocal/NOAA'
task.destination_name = 'T_AmbientCGFoam_Experiment'
task.automated = True
task.save = False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture = assets.load_asset(path)
if not texture:
    raise RuntimeError('Foam texture import failed')
texture.set_editor_property('srgb',False)
material = assets.load_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Experiment')
if not material:
    raise RuntimeError('Missing foam trial')
nodes = lib.get_material_expressions(material)
def find(cls,pos):
    result = next((n for n in nodes if isinstance(n,cls) and lib.get_material_expression_node_position(n)==pos),None)
    if not result:
        raise RuntimeError('Missing foam node at '+str(pos))
    return result
find(unreal.MaterialExpressionTextureSample,(-800,1600)).set_editor_property('texture',texture)
find(unreal.MaterialExpressionSubtract,(-600,1600)).set_editor_property('const_b',.10)
find(unreal.MaterialExpressionMultiply,(-400,1600)).set_editor_property('const_b',2.0)
errors = lib.recompile_material(material)
if errors:
    raise RuntimeError(str(errors))
print('FOAM_TEXTURE_EXPERIMENT_READY; unsaved')
