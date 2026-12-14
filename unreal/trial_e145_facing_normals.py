"""Disable native water refraction in an unsaved disposable material chain."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable project required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);lib=unreal.MaterialEditingLibrary
body=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional').get_water_body_component();source=body.get_water_material();parent=source.get_editor_property('parent');base=parent.get_editor_property('parent')
paths=['/Game/GeneratedLocal/Materials/M_E145FacingNormals','/Game/GeneratedLocal/Materials/MI_E145FacingNormalsParent','/Game/GeneratedLocal/Materials/MI_E145FacingNormals']
if any(assets.does_asset_exist(x) for x in paths):raise RuntimeError('Trial assets already exist')
m=assets.duplicate_asset(base.get_path_name().split('.')[0],paths[0]);mid=assets.duplicate_asset(parent.get_path_name().split('.')[0],paths[1]);inst=assets.duplicate_asset(source.get_path_name().split('.')[0],paths[2])
if not all((m,mid,inst)):raise RuntimeError('Material copy failed')
mid.set_editor_property('parent',m);inst.set_editor_property('parent',mid)
old=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
if not old:raise RuntimeError('Missing attributes')
def node(cls,x,y):return lib.create_material_expression(m,cls,x,y)
def link(a,out,b,inp):
 if not lib.connect_material_expressions(a,out,b,inp):raise RuntimeError('Cannot connect '+str(inp)+' '+str(lib.get_material_expression_input_names(b)))
br=node(unreal.MaterialExpressionBreakMaterialAttributes,-1800,3800);link(old,'',br,'Attr')
cam=node(unreal.MaterialExpressionCameraPositionWS,-1800,4100);world=node(unreal.MaterialExpressionWorldPosition,-1800,4300)
def zmask(src,y):
 n=node(unreal.MaterialExpressionComponentMask,-1600,y)
 for c in ('r','g','b','a'):n.set_editor_property(c,c=='b')
 link(src,'',n,'');return n
cz=zmask(cam,4100);wz=zmask(world,4300);delta=node(unreal.MaterialExpressionSubtract,-1400,4100);link(cz,'',delta,'A');link(wz,'',delta,'B')
height=node(unreal.MaterialExpressionDivide,-1200,4100);height.set_editor_property('const_b',1.0);link(delta,'',height,'A');above=node(unreal.MaterialExpressionSaturate,-1000,4100);link(height,'',above,'')
threshold=node(unreal.MaterialExpressionCeil,-850,4100);link(above,'',threshold,'')
face=node(unreal.MaterialExpressionTwoSidedSign,-1200,4400);blend=node(unreal.MaterialExpressionLinearInterpolate,-800,4200);blend.set_editor_property('const_a',1.0);link(face,'',blend,'B');link(threshold,'',blend,'Alpha')
normal=node(unreal.MaterialExpressionMultiply,-500,3900);link(br,'Normal',normal,'A');link(blend,'',normal,'B')
setter=node(unreal.MaterialExpressionSetMaterialAttributes,-200,3900)
def signed(v):return v if v<2**31 else v-2**32
guid=unreal.Guid()
for field,value in zip(('a','b','c','d'),(0x0FA2821A,0x200F4A4A,0xB719B789,0xC1259C64)):guid.set_editor_property(field,signed(value))
setter.set_editor_property('attribute_set_types',[guid]);names=lib.get_material_expression_input_names(setter);link(old,'',setter,names[0]);link(normal,'',setter,names[1])
if not lib.connect_material_property(setter,'',unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES):raise RuntimeError('Cannot connect attributes')
errors=lib.recompile_material(m)
if errors:raise RuntimeError('Material compile errors '+str(errors))
body.set_water_material(inst);print('FACING_NORMALS_TRIAL_READY')
