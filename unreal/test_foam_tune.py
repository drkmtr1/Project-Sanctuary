"""Narrow and soften the disposable textured-foam experiment."""
from pathlib import Path
import unreal
root = Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib = unreal.MaterialEditingLibrary
material = assets.load_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Experiment')
if not material:
    raise RuntimeError('Missing foam trial')
nodes = lib.get_material_expressions(material)
def find(cls,pos):
    result = next((n for n in nodes if isinstance(n,cls) and lib.get_material_expression_node_position(n)==pos),None)
    if not result:
        raise RuntimeError('Missing foam node '+str(pos))
    return result
guide = find(unreal.MaterialExpressionTextureSample,(-800,900))
mix = find(unreal.MaterialExpressionMultiply,(-200,1000))
strength = find(unreal.MaterialExpressionMultiply,(0,1000))
power = lib.create_material_expression(material,unreal.MaterialExpressionPower,-400,800)
power.set_editor_property('const_exponent',2.5)
if not lib.connect_material_expressions(guide,'R',power,'Base') or not lib.connect_material_expressions(power,'',mix,'A'):
    raise RuntimeError('Could not narrow foam band')
strength.set_editor_property('const_b',.30)
errors = lib.recompile_material(material)
if errors:
    raise RuntimeError(str(errors))
print('FOAM_TUNED_EXPERIMENT_READY; unsaved')
