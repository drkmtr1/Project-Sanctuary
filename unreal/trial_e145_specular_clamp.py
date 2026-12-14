"""Disable native water refraction in an unsaved disposable material chain."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);lib=unreal.MaterialEditingLibrary
body=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional').get_water_body_component();source=body.get_water_material();parent=source.get_editor_property('parent');base=parent.get_editor_property('parent')
paths=['/Game/GeneratedLocal/Materials/M_E145SpecularClamp','/Game/GeneratedLocal/Materials/MI_E145SpecularClampParent','/Game/GeneratedLocal/Materials/MI_E145SpecularClamp']
if any(assets.does_asset_exist(x) for x in paths):raise RuntimeError('Trial assets already exist')
m=assets.duplicate_asset(base.get_path_name().split('.')[0],paths[0]);mid=assets.duplicate_asset(parent.get_path_name().split('.')[0],paths[1]);inst=assets.duplicate_asset(source.get_path_name().split('.')[0],paths[2])
if not all((m,mid,inst)):raise RuntimeError('Material copy failed')
mid.set_editor_property('parent',m);inst.set_editor_property('parent',mid)
old=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
if not old:raise RuntimeError('Missing material attributes')
br=lib.create_material_expression(m,unreal.MaterialExpressionBreakMaterialAttributes,-1600,3500)
if not lib.connect_material_expressions(old,'',br,'Attr'):raise RuntimeError('Cannot break attributes')
clamp=lib.create_material_expression(m,unreal.MaterialExpressionMin,-1300,3500);clamp.set_editor_property('const_b',0.22)
if not lib.connect_material_expressions(br,'Specular',clamp,'A'):raise RuntimeError('Cannot sample specular')
setter=lib.create_material_expression(m,unreal.MaterialExpressionSetMaterialAttributes,-1000,3500)
def signed(v):return v if v<2**31 else v-2**32
guid=unreal.Guid()
for field,value in zip(('a','b','c','d'),(0x9FDAB399,0x25564CC9,0x8CD2D572,0xC12C8FED)):guid.set_editor_property(field,signed(value))
setter.set_editor_property('attribute_set_types',[guid]);names=lib.get_material_expression_input_names(setter)
if not lib.connect_material_expressions(old,'',setter,names[0]) or not lib.connect_material_expressions(clamp,'',setter,names[1]):raise RuntimeError('Cannot set specular')
if not lib.connect_material_property(setter,'',unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES):raise RuntimeError('Cannot connect attributes')
errors=lib.recompile_material(m)
if errors:raise RuntimeError('Material compile errors '+str(errors))
body.set_water_material(inst);print('SPECULAR_CLAMP_TRIAL_READY')
