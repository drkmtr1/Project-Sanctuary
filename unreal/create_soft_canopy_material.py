"""Create a softly blended, illustrative park-ground material from local data."""
from pathlib import Path
import unreal


def create_soft_canopy_material(root):
    root = Path(root)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    lib = unreal.MaterialEditingLibrary
    texture_path = '/Game/GeneratedLocal/NOAA/T_CanopySoft45'
    material_path = '/Game/GeneratedLocal/Materials/M_TerrainCanopySoft45'
    if assets.does_asset_exist(texture_path) or assets.does_asset_exist(material_path):
        raise RuntimeError('Refusing to overwrite park-ground assets')
    task = unreal.AssetImportTask()
    task.filename = str(root / 'data/derived/noaa_ccap_2021/canopy_soft_experiment_45.png')
    task.destination_path = '/Game/GeneratedLocal/NOAA'
    task.destination_name = 'T_CanopySoft45'
    task.automated = True
    task.save = True
    tools.import_asset_tasks([task])
    texture = assets.load_asset(texture_path)
    if not texture:
        raise RuntimeError('Could not import canopy tint')
    texture.set_editor_property('srgb', False)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
    texture.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
    assets.save_loaded_asset(texture, False)
    material = assets.duplicate_asset('/Game/GeneratedLocal/Materials/M_TerrainHeightApprox', material_path)
    if not material:
        raise RuntimeError('Could not duplicate terrain material')
    props = (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_NORMAL, unreal.MaterialProperty.MP_ROUGHNESS)
    blends = [lib.get_material_property_input_node(material, prop) for prop in props]
    inputs = [lib.get_inputs_for_material_expression(material, blend) for blend in blends]
    if any(len(items) != 3 or not items[2] for items in inputs):
        raise RuntimeError('Unexpected terrain material graph')
    def node(cls, x, y):
        return lib.create_material_expression(material, cls, x, y)
    def link(a, out, b, name):
        if not lib.connect_material_expressions(a, out, b, name):
            raise RuntimeError('Cannot connect park-ground material')
    position = node(unreal.MaterialExpressionWorldPosition, -1800, 1000)
    xy = node(unreal.MaterialExpressionComponentMask, -1600, 1000)
    for key,value in (('r',True),('g',True),('b',False),('a',False)):
        xy.set_editor_property(key,value)
    link(position,'',xy,'')
    scale = node(unreal.MaterialExpressionMultiply,-1400,1000)
    scale.set_editor_property('const_b',1/200000)
    link(xy,'',scale,'A')
    offset = node(unreal.MaterialExpressionAdd,-1200,1000)
    offset.set_editor_property('const_b',.5)
    link(scale,'',offset,'A')
    sample = node(unreal.MaterialExpressionTextureSample,-1000,1000)
    sample.set_editor_property('texture',texture)
    sample.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    link(offset,'',sample,'Coordinates')
    combined = node(unreal.MaterialExpressionMax,-600,1000)
    link(inputs[0][2],'',combined,'A')
    link(sample,'R',combined,'B')
    for blend in blends:
        link(combined,'',blend,'Alpha')
    errors = lib.recompile_material(material)
    if errors:
        raise RuntimeError(str(errors))
    if not assets.save_loaded_asset(material,False):
        raise RuntimeError('Could not save park-ground material')
    return material
