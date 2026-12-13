"""Try an opaque, terrain-textured contact blend in a disposable project."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'): raise RuntimeError('Use disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); lib=unreal.MaterialEditingLibrary
target='/Game/GeneratedLocal/Materials/M_ContactSandBlend_Trial'
if assets.does_asset_exist(target): raise RuntimeError('Refusing to overwrite trial')
m=assets.duplicate_asset('/Game/GeneratedLocal/Materials/M_ContactMask_ContourTrial',target)
if not m: raise RuntimeError('Missing contour material')
mask=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_OPACITY_MASK)
base=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_BASE_COLOR)
rough=lib.get_material_property_input_node(m,unreal.MaterialProperty.MP_ROUGHNESS)
if not all((mask,base,rough)): raise RuntimeError('Unexpected material graph')
m.set_editor_property('blend_mode',unreal.BlendMode.BLEND_OPAQUE)
def node(cls,x,y):return lib.create_material_expression(m,cls,x,y)
def link(a,o,b,i):
    if not lib.connect_material_expressions(a,o,b,i): raise RuntimeError('Cannot connect trial graph')
wp=node(unreal.MaterialExpressionWorldPosition,-1800,9000)
xy=node(unreal.MaterialExpressionComponentMask,-1600,9000)
for c in ('r','g','b','a'): xy.set_editor_property(c,c in ('r','g'))
link(wp,'',xy,'')
uv=node(unreal.MaterialExpressionMultiply,-1400,9000); uv.set_editor_property('const_b',.005); link(xy,'',uv,'A')
for index,(stem,old,prop,sampler,output) in enumerate((('sand_03_diff_2k',base,unreal.MaterialProperty.MP_BASE_COLOR,unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,'RGB'),('sand_03_rough_2k',rough,unreal.MaterialProperty.MP_ROUGHNESS,unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,'R'))):
    texture=assets.load_asset('/Game/ThirdPartyLocal/PolyHaven/Sand03/'+stem)
    if not texture: raise RuntimeError('Missing sand texture '+stem)
    sample=node(unreal.MaterialExpressionTextureSample,-1000,9000+index*200); sample.set_editor_property('texture',texture); sample.set_editor_property('sampler_type',sampler); link(uv,'',sample,'Coordinates')
    blend=node(unreal.MaterialExpressionLinearInterpolate,-600,9000+index*200); link(sample,output,blend,'A'); link(old,'',blend,'B'); link(mask,'R',blend,'Alpha')
    if not lib.connect_material_property(blend,'',prop): raise RuntimeError('Cannot set blended property')
errors=lib.recompile_material(m)
if errors: raise RuntimeError(str(errors))
print('OPAQUE_CONTACT_SAND_TRIAL_READY; unsaved')
