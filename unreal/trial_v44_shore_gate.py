"""Try a terrain-derived foam mask in a disposable duplicate of native water.

No production assets are edited or saved. Visual diagnostic, not a final shader.
"""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
variant=globals().get('SHORE_GATE_VARIANT','v44')
if variant not in ('v44','v46','v46coast'):raise RuntimeError('Unexpected shoreline gate version')
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/ProductionCheckE462').resolve():raise RuntimeError('Disposable copy required')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);lib=unreal.MaterialEditingLibrary
ocean=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');body=ocean.get_water_body_component();src=body.get_water_material()
paths=['/Game/GeneratedLocal/Materials/M_GatedOceanTest','/Game/GeneratedLocal/Materials/MI_GatedOceanParentTest','/Game/GeneratedLocal/Materials/MI_GatedOceanTest','/Game/GeneratedLocal/NOAA/T_V44ShoreGateTest']
if any(assets.does_asset_exist(p) for p in paths):raise RuntimeError('Refusing to overwrite diagnostic assets')
parent=src.get_editor_property('parent');base=parent.get_editor_property('parent')
mat=assets.duplicate_asset(base.get_path_name().split('.')[0],paths[0]);mid=assets.duplicate_asset(parent.get_path_name().split('.')[0],paths[1]);inst=assets.duplicate_asset(src.get_path_name().split('.')[0],paths[2])
if not all((mat,mid,inst)):raise RuntimeError('Material duplicate failed')
mid.set_editor_property('parent',mat);inst.set_editor_property('parent',mid)
t=unreal.AssetImportTask();t.filename=str(root/f'data/derived/{variant}_shoreline_gate_experiment/{variant}_shoreline_gate.png');t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name='T_V44ShoreGateTest';t.automated=True;t.save=False;unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);tex=assets.load_asset(paths[3])
if not tex:raise RuntimeError('Texture import failed')
tex.set_editor_property('srgb',False);tex.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP);tex.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
def node(cls,x,y):
 n=lib.create_material_expression(mat,cls,x,y)
 if not n:raise RuntimeError('Cannot create '+str(cls))
 return n
def link(a,out,b,inp):
 if not lib.connect_material_expressions(a,out,b,inp):raise RuntimeError('Cannot connect '+str(inp)+' source='+str(lib.get_material_expression_output_names(a))+' dest='+str(lib.get_material_expression_input_names(b)))
old=lib.get_material_property_input_node(mat,unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
if not old:raise RuntimeError('Missing ocean material attributes')
wp=node(unreal.MaterialExpressionWorldPosition,-2200,3000);axes=[]
mapping=(('r',25600.,204800.),('g',51200.,153600.)) if variant=='v46coast' else (('r',25600.,102400.),('g',26200.,51200.))
for row,(axis,offset,span) in enumerate(mapping):
 mask=node(unreal.MaterialExpressionComponentMask,-2000,3000+row*180)
 for k in ('r','g','b','a'):mask.set_editor_property(k,k==axis)
 link(wp,'',mask,'');add=node(unreal.MaterialExpressionAdd,-1800,3000+row*180);add.set_editor_property('const_b',offset);link(mask,'',add,'A');div=node(unreal.MaterialExpressionDivide,-1600,3000+row*180);div.set_editor_property('const_b',span);link(add,'',div,'A');axes.append(div)
uv=node(unreal.MaterialExpressionAppendVector,-1400,3000);link(axes[0],'',uv,'A');link(axes[1],'',uv,'B')
sample=node(unreal.MaterialExpressionTextureSample,-1200,3000);sample.set_editor_property('texture',tex);sample.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR);link(uv,'',sample,'Coordinates')
clock=node(unreal.MaterialExpressionTime,-1200,3400);rate=node(unreal.MaterialExpressionMultiply,-1000,3400);rate.set_editor_property('const_b',0.14);link(clock,'',rate,'A')
dist=node(unreal.MaterialExpressionMultiply,-1000,3200);dist.set_editor_property('const_b',2.0);link(sample,'G',dist,'A')
phase=node(unreal.MaterialExpressionAdd,-800,3300);link(dist,'',phase,'A');link(rate,'',phase,'B');wave=node(unreal.MaterialExpressionSine,-600,3300);link(phase,'',wave,'')
cut=node(unreal.MaterialExpressionSubtract,-400,3300);cut.set_editor_property('const_b',0.75);link(wave,'',cut,'A');sharp=node(unreal.MaterialExpressionMultiply,-200,3300);sharp.set_editor_property('const_b',4.0);link(cut,'',sharp,'A');sat=node(unreal.MaterialExpressionSaturate,0,3300);link(sharp,'',sat,'')
foam=node(unreal.MaterialExpressionMultiply,200,3100);link(sample,'R',foam,'A');link(sat,'',foam,'B')
noise_tex=assets.load_asset('/Game/GeneratedLocal/NOAA/T_AmbientCGFoam_Provisional')
if not noise_tex:raise RuntimeError('Licensed foam texture missing')
xy=node(unreal.MaterialExpressionComponentMask,-1200,3900);xy.set_editor_property('r',True);xy.set_editor_property('g',True);link(wp,'',xy,'')
scale=node(unreal.MaterialExpressionDivide,-1000,3900);scale.set_editor_property('const_b',450.0);link(xy,'',scale,'A')
ns=node(unreal.MaterialExpressionTextureSample,-800,3900);ns.set_editor_property('texture',noise_tex);ns.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR);link(scale,'',ns,'Coordinates')
contrast=node(unreal.MaterialExpressionSubtract,-600,3900);contrast.set_editor_property('const_b',0.25);link(ns,'R',contrast,'A')
boost=node(unreal.MaterialExpressionMultiply,-400,3900);boost.set_editor_property('const_b',2.0);link(contrast,'',boost,'A')
clip=node(unreal.MaterialExpressionSaturate,-200,3900);link(boost,'',clip,'')
textured=node(unreal.MaterialExpressionMultiply,300,3600);link(foam,'',textured,'A');link(clip,'',textured,'B')
amount=node(unreal.MaterialExpressionMultiply,400,3100);amount.set_editor_property('const_b',0.7);link(textured,'',amount,'A')
br=node(unreal.MaterialExpressionBreakMaterialAttributes,400,3400);link(old,'',br,'Attr');emit=node(unreal.MaterialExpressionAdd,600,3200);link(br,'EmissiveColor',emit,'A');link(amount,'',emit,'B')
setter=node(unreal.MaterialExpressionSetMaterialAttributes,800,3200)
def signed(v):return v if v<2**31 else v-2**32
guid=unreal.Guid()
for field,value in zip(('a','b','c','d'),(0xB769B54D,0xD08D4440,0xABC21BA6,0xCD27D0E2)):guid.set_editor_property(field,signed(value))
setter.set_editor_property('attribute_set_types',[guid])
names=lib.get_material_expression_input_names(setter);print('SETTER_INPUTS',names);link(old,'',setter,names[0]);link(emit,'',setter,names[1])
if not lib.connect_material_property(setter,'',unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES):raise RuntimeError('Cannot connect material attributes')
errors=lib.recompile_material(mat)
if errors:raise RuntimeError('Material compile errors: '+str(errors))
body.set_water_material(inst)
print('GATED_NATIVE_OCEAN_DIAGNOSTIC_READY')
