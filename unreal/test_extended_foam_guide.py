"""Replace only the disposable foam trial's guide with the extended guide."""
import json
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib=unreal.MaterialEditingLibrary
path='/Game/GeneratedLocal/NOAA/T_ArtisticFoam_Extended'
if assets.does_asset_exist(path): raise RuntimeError('Extended guide already exists')
task=unreal.AssetImportTask()
task.filename=str(root/'data/derived/noaa_cudem_9428/artistic_foam_extended.png')
task.destination_path='/Game/GeneratedLocal/NOAA'
task.destination_name='T_ArtisticFoam_Extended'
task.automated=True; task.save=False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture=assets.load_asset(path)
material=assets.load_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Experiment')
if not texture or not material: raise RuntimeError('Missing foam trial assets')
texture.set_editor_property('srgb',False)
texture.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP)
texture.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
nodes=lib.get_material_expressions(material)
def find(cls,pos):
    result=next((n for n in nodes if isinstance(n,cls) and lib.get_material_expression_node_position(n)==pos),None)
    if not result: raise RuntimeError('Missing guide node '+str(pos))
    return result
data=json.loads((root/'data/derived/noaa_cudem_9428/artistic_foam_extended.json').read_text())
find(unreal.MaterialExpressionTextureSample,(-800,900)).set_editor_property('texture',texture)
for index,y in enumerate((900,1050)):
    find(unreal.MaterialExpressionAdd,(-1400,y)).set_editor_property('const_b',data['unreal_xy_offset_cm'][index])
    find(unreal.MaterialExpressionDivide,(-1200,y)).set_editor_property('const_b',data['unreal_xy_span_cm'][index])
errors=lib.recompile_material(material)
if errors: raise RuntimeError(str(errors))
print('EXTENDED_FOAM_GUIDE_READY; unsaved')
