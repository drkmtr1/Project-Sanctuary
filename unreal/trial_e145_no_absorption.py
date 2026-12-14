"""Disable native water refraction in an unsaved disposable material chain."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);lib=unreal.MaterialEditingLibrary
body=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional').get_water_body_component();source=body.get_water_material();parent=source.get_editor_property('parent');base=parent.get_editor_property('parent')
paths=['/Game/GeneratedLocal/Materials/M_E145NoAbsorption','/Game/GeneratedLocal/Materials/MI_E145NoAbsorptionParent','/Game/GeneratedLocal/Materials/MI_E145NoAbsorption']
if any(assets.does_asset_exist(x) for x in paths):raise RuntimeError('Trial assets already exist')
m=assets.duplicate_asset(base.get_path_name().split('.')[0],paths[0]);mid=assets.duplicate_asset(parent.get_path_name().split('.')[0],paths[1]);inst=assets.duplicate_asset(source.get_path_name().split('.')[0],paths[2])
if not all((m,mid,inst)):raise RuntimeError('Material copy failed')
mid.set_editor_property('parent',m);inst.set_editor_property('parent',mid)
nodes=[n for n in lib.get_material_expressions(m) if isinstance(n,unreal.MaterialExpressionSingleLayerWaterMaterialOutput)]
if len(nodes)!=1:raise RuntimeError('Unexpected water output count')
zero=lib.create_material_expression(m,unreal.MaterialExpressionConstant,-3000,4000);zero.set_editor_property('r',0.0)
if not lib.connect_material_expressions(zero,'',nodes[0],'AbsorptionCoefficients'):raise RuntimeError('Cannot connect absorption diagnostic')
errors=lib.recompile_material(m)
if errors:raise RuntimeError('Material compile errors '+str(errors))
body.set_water_material(inst);print('NO_ABSORPTION_TRIAL_READY')
