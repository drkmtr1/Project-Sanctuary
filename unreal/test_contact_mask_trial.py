"""Create disposable whole-ocean masked control and terrain contact trial."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib=unreal.MaterialEditingLibrary
texpath='/Game/GeneratedLocal/NOAA/T_ContactMask_Trial'
controlpath='/Game/GeneratedLocal/Materials/M_ContactMask_Control'
trialpath='/Game/GeneratedLocal/Materials/M_ContactMask_Trial'
if any(assets.does_asset_exist(x) for x in (texpath,controlpath,trialpath)):
    raise RuntimeError('Refusing to overwrite trial assets')
task=unreal.AssetImportTask(); task.filename=str(root/'data/derived/water_transition_experiment/contact_mask_trial/contact_mask.png'); task.destination_path='/Game/GeneratedLocal/NOAA'; task.destination_name='T_ContactMask_Trial'; task.automated=True; task.save=False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture=assets.load_asset(texpath)
if not texture: raise RuntimeError('Contact texture failed to import')
texture.set_editor_property('srgb',False)
texture.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP); texture.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
source='/Game/GeneratedLocal/Materials/M_ArtisticFoam_Provisional'
control=assets.duplicate_asset(source,controlpath)
material=assets.duplicate_asset(source,trialpath)
if not control or not material: raise RuntimeError('Cannot duplicate water material')
for mat in (control,material):
    mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property('dither_opacity_mask',True)
    mat.set_editor_property('opacity_mask_clip_value',0.5)
def node(cls,x,y): return lib.create_material_expression(material,cls,x,y)
def link(a,out,b,name):
    if not lib.connect_material_expressions(a,out,b,name): raise RuntimeError('Contact mask graph connection failed')
world=node(unreal.MaterialExpressionWorldPosition,-1800,8000)
axes=[]
for i,(channel,offset,span) in enumerate((('r',-12000.,8000.),('g',8000.,6000.))):
    mask=node(unreal.MaterialExpressionComponentMask,-1600,8000+i*150)
    for c in ('r','g','b','a'): mask.set_editor_property(c,c==channel)
    link(world,'',mask,'')
    add=node(unreal.MaterialExpressionAdd,-1400,8000+i*150); add.set_editor_property('const_b',offset); link(mask,'',add,'A')
    divide=node(unreal.MaterialExpressionDivide,-1200,8000+i*150); divide.set_editor_property('const_b',span); link(add,'',divide,'A'); axes.append(divide)
uv=node(unreal.MaterialExpressionAppendVector,-1000,8000); link(axes[0],'',uv,'A'); link(axes[1],'',uv,'B')
sample=node(unreal.MaterialExpressionTextureSample,-800,8000); sample.set_editor_property('texture',texture); sample.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR); link(uv,'',sample,'Coordinates')
if not lib.connect_material_property(sample,'R',unreal.MaterialProperty.MP_OPACITY_MASK): raise RuntimeError('Cannot connect mask')
for mat in (control,material):
    errors=lib.recompile_material(mat)
    if errors: raise RuntimeError(str(errors))
print('CONTACT_MASK_TRIAL_READY; disposable assets, unsaved maps')
