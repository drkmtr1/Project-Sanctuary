"""Test a low-strength animated foam tint in an unsaved disposable map."""
import json
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
lib = unreal.MaterialEditingLibrary
texpath = '/Game/GeneratedLocal/NOAA/T_ArtisticFoam_Experiment'
matpath = '/Game/GeneratedLocal/Materials/M_ArtisticFoam_Experiment'
if assets.does_asset_exist(texpath) or assets.does_asset_exist(matpath):
    raise RuntimeError('Refusing to overwrite foam trial')
meta = json.loads((root/'data/derived/noaa_cudem_9428/artistic_foam_mask.json').read_text())
task = unreal.AssetImportTask()
task.filename = str(root/'data/derived/noaa_cudem_9428/artistic_foam_mask.png')
task.destination_path = '/Game/GeneratedLocal/NOAA'
task.destination_name = 'T_ArtisticFoam_Experiment'
task.automated = True
task.save = False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture = assets.load_asset(texpath)
if not texture:
    raise RuntimeError('Foam mask import failed')
texture.set_editor_property('srgb',False)
texture.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP)
texture.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
material = assets.duplicate_asset('/Game/GeneratedLocal/Materials/M_Water_WavePreview',matpath)
if not material:
    raise RuntimeError('Water material duplication failed')
base = lib.get_material_property_input_node(material,unreal.MaterialProperty.MP_BASE_COLOR)
samples = [n for n in lib.get_material_expressions(material) if isinstance(n,unreal.MaterialExpressionTextureSample)]
if not base or len(samples) != 1:
    raise RuntimeError('Unexpected water material graph')
def node(cls,x,y):
    return lib.create_material_expression(material,cls,x,y)
def link(a,out,b,name):
    if not lib.connect_material_expressions(a,out,b,name):
        raise RuntimeError('Foam expression connection failed')
world = node(unreal.MaterialExpressionWorldPosition,-1800,900)
axes = []
for index,channel in enumerate(('r','g')):
    mask = node(unreal.MaterialExpressionComponentMask,-1600,900+index*150)
    for c in ('r','g','b','a'):
        mask.set_editor_property(c,c==channel)
    link(world,'',mask,'')
    add = node(unreal.MaterialExpressionAdd,-1400,900+index*150)
    add.set_editor_property('const_b',meta['unreal_xy_offset_cm'][index])
    link(mask,'',add,'A')
    divide = node(unreal.MaterialExpressionDivide,-1200,900+index*150)
    divide.set_editor_property('const_b',meta['unreal_xy_span_cm'][index])
    link(add,'',divide,'A')
    axes.append(divide)
uv = node(unreal.MaterialExpressionAppendVector,-1000,900)
link(axes[0],'',uv,'A'); link(axes[1],'',uv,'B')
guide = node(unreal.MaterialExpressionTextureSample,-800,900)
guide.set_editor_property('texture',texture)
guide.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
link(uv,'',guide,'Coordinates')
shift = node(unreal.MaterialExpressionAdd,-800,1200)
shift.set_editor_property('const_b',.5)
link(samples[0],'R',shift,'A')
noise = node(unreal.MaterialExpressionSaturate,-600,1200)
link(shift,'',noise,'')
power = node(unreal.MaterialExpressionPower,-400,1200)
power.set_editor_property('const_exponent',2.0)
link(noise,'',power,'Base')
mix = node(unreal.MaterialExpressionMultiply,-200,1000)
link(guide,'R',mix,'A'); link(power,'',mix,'B')
strength = node(unreal.MaterialExpressionMultiply,0,1000)
strength.set_editor_property('const_b',.45)
link(mix,'',strength,'A')
white = node(unreal.MaterialExpressionConstant3Vector,0,1200)
white.set_editor_property('constant',unreal.LinearColor(.75,.85,.82,1))
blend = node(unreal.MaterialExpressionLinearInterpolate,250,900)
link(base,'',blend,'A'); link(white,'',blend,'B'); link(strength,'',blend,'Alpha')
if not lib.connect_material_property(blend,'',unreal.MaterialProperty.MP_BASE_COLOR):
    raise RuntimeError('Could not connect foam color')
errors = lib.recompile_material(material)
if errors:
    raise RuntimeError(str(errors))
ocean = next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Ocean plane - datum and material approximation')
ocean.static_mesh_component.set_material(0,material)
print('ARTISTIC_FOAM_EXPERIMENT_READY; unsaved')
