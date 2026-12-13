"""Add fine moving procedural breakup to the disposable foam trial."""
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):
    raise RuntimeError('Use a disposable project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib = unreal.MaterialEditingLibrary
path = '/Game/GeneratedLocal/NOAA/T_FoamNoise_Experiment'
if assets.does_asset_exist(path):
    raise RuntimeError('Refusing to overwrite noise texture')
task = unreal.AssetImportTask()
task.filename = str(root/'data/derived/noaa_cudem_9428/foam_noise_experiment.png')
task.destination_path = '/Game/GeneratedLocal/NOAA'
task.destination_name = 'T_FoamNoise_Experiment'
task.automated = True
task.save = False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture = assets.load_asset(path)
if not texture:
    raise RuntimeError('Noise texture import failed')
texture.set_editor_property('srgb',False)
material = assets.load_asset('/Game/GeneratedLocal/Materials/M_ArtisticFoam_Experiment')
if not material:
    raise RuntimeError('Missing foam trial material')
nodes = lib.get_material_expressions(material)
mix = next((n for n in nodes if isinstance(n,unreal.MaterialExpressionMultiply)
            and lib.get_material_expression_node_position(n)==(-200,1000)),None)
if not mix:
    raise RuntimeError('Missing foam strength node')
def node(cls,x,y):
    return lib.create_material_expression(material,cls,x,y)
def link(a,out,b,name):
    if not lib.connect_material_expressions(a,out,b,name):
        raise RuntimeError('Foam breakup expression failed')
world = node(unreal.MaterialExpressionWorldPosition,-1600,1600)
xy = node(unreal.MaterialExpressionComponentMask,-1400,1600)
for name,value in (('r',True),('g',True),('b',False),('a',False)):
    xy.set_editor_property(name,value)
link(world,'',xy,'')
scale = node(unreal.MaterialExpressionMultiply,-1200,1600)
scale.set_editor_property('const_b',1/2000)
link(xy,'',scale,'A')
pan = node(unreal.MaterialExpressionPanner,-1000,1600)
pan.set_editor_property('speed_x',.008)
pan.set_editor_property('speed_y',.004)
link(scale,'',pan,'Coordinate')
sample = node(unreal.MaterialExpressionTextureSample,-800,1600)
sample.set_editor_property('texture',texture)
sample.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
link(pan,'',sample,'Coordinates')
threshold = node(unreal.MaterialExpressionSubtract,-600,1600)
threshold.set_editor_property('const_b',.50)
link(sample,'R',threshold,'A')
contrast = node(unreal.MaterialExpressionMultiply,-400,1600)
contrast.set_editor_property('const_b',8.0)
link(threshold,'',contrast,'A')
clamp = node(unreal.MaterialExpressionSaturate,-200,1600)
link(contrast,'',clamp,'')
link(clamp,'',mix,'B')
errors = lib.recompile_material(material)
if errors:
    raise RuntimeError(str(errors))
print('FOAM_BREAKUP_EXPERIMENT_READY; unsaved')
