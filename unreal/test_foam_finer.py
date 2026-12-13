"""Reduce foam breakup scale in the current disposable material trial."""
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
scale = next((n for n in nodes if isinstance(n,unreal.MaterialExpressionMultiply) and lib.get_material_expression_node_position(n)==(-1200,1600)),None)
pan = next((n for n in nodes if isinstance(n,unreal.MaterialExpressionPanner) and lib.get_material_expression_node_position(n)==(-1000,1600)),None)
if not scale or not pan:
    raise RuntimeError('Missing foam breakup nodes')
scale.set_editor_property('const_b',1/300)
pan.set_editor_property('speed_x',.04)
pan.set_editor_property('speed_y',.02)
errors = lib.recompile_material(material)
if errors:
    raise RuntimeError(str(errors))
print('FOAM_FINER_EXPERIMENT_READY; unsaved')
