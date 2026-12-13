"""Create the tested illustrative park lawn material from local inputs."""
from pathlib import Path
import unreal

def create_park_lawn_material(root):
    root=Path(root)
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools=unreal.AssetToolsHelpers.get_asset_tools()
    lib=unreal.MaterialEditingLibrary
    folder='/Game/ThirdPartyLocal/PolyHaven/LeafyGrass'
    target='/Game/GeneratedLocal/Materials/M_ParkLawn'
    guide_path='/Game/GeneratedLocal/NOAA/T_ParkGroundDry'
    if assets.does_asset_exist(target) or assets.does_asset_exist(guide_path) or assets.does_directory_exist(folder):
        raise RuntimeError('Refusing to overwrite lawn assets')
    def import_texture(filename,destination,name,kind):
        task=unreal.AssetImportTask()
        task.filename=str(filename); task.destination_path=destination; task.destination_name=name
        task.automated=True; task.save=True
        tools.import_asset_tasks([task])
        texture=assets.load_asset(destination+'/'+name)
        if not texture: raise RuntimeError('Missing texture '+name)
        if kind!='color': texture.set_editor_property('srgb',False)
        if kind=='normal': texture.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
        if kind=='mask':
            texture.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_MASKS)
            texture.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP)
            texture.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
        if not assets.save_loaded_asset(texture,False): raise RuntimeError('Could not save '+name)
        return texture
    textures={}
    for kind,filename in [('color','leafy_grass_diff_2k.jpg'),('normal','leafy_grass_nor_dx_2k.jpg'),('rough','leafy_grass_rough_2k.jpg')]:
        textures[kind]=import_texture(root/'data/raw/polyhaven_leafy_grass'/filename,folder,'T_Leafy_'+kind,kind)
    dry=import_texture(root/'data/derived/noaa_ccap_2021/park_ground_dry_experiment.png','/Game/GeneratedLocal/NOAA','T_ParkGroundDry','mask')
    material=assets.duplicate_asset('/Game/GeneratedLocal/Materials/M_TerrainCanopySoft45',target)
    if not material: raise RuntimeError('Could not duplicate base terrain material')
    props=(unreal.MaterialProperty.MP_BASE_COLOR,unreal.MaterialProperty.MP_NORMAL,unreal.MaterialProperty.MP_ROUGHNESS)
    original=[lib.get_material_property_input_node(material,p) for p in props]
    old=[n for n in lib.get_material_expressions(material) if isinstance(n,unreal.MaterialExpressionTextureSample) and n.get_editor_property('texture') and n.get_editor_property('texture').get_name()=='T_CanopySoft45']
    if len(old)!=1 or not all(original): raise RuntimeError('Unexpected base terrain graph')
    uv=lib.get_inputs_for_material_expression(material,old[0])[0]
    if not uv: raise RuntimeError('Missing guide coordinates')
    def node(cls,x,y): return lib.create_material_expression(material,cls,x,y)
    def link(a,out,b,name):
        if not lib.connect_material_expressions(a,out,b,name): raise RuntimeError('Lawn graph connection failed')
    guide=node(unreal.MaterialExpressionTextureSample,-1200,2200)
    guide.set_editor_property('texture',dry); guide.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    link(uv,'',guide,'Coordinates')
    delta=node(unreal.MaterialExpressionSubtract,-900,2200); link(guide,'R',delta,'A'); link(old[0],'R',delta,'B')
    strength=node(unreal.MaterialExpressionMultiply,-700,2200); strength.set_editor_property('const_b',1.25); link(delta,'',strength,'A')
    alpha=node(unreal.MaterialExpressionSaturate,-500,2200); link(strength,'',alpha,'')
    wp=node(unreal.MaterialExpressionWorldPosition,-1400,2500)
    xy=node(unreal.MaterialExpressionComponentMask,-1200,2500)
    for name,value in (('r',True),('g',True),('b',False),('a',False)): xy.set_editor_property(name,value)
    link(wp,'',xy,'')
    scale=node(unreal.MaterialExpressionMultiply,-1000,2500); scale.set_editor_property('const_b',.005); link(xy,'',scale,'A')
    for i,(kind,prop) in enumerate(zip(('color','normal','rough'),props)):
        sample=node(unreal.MaterialExpressionTextureSample,-700,2600+i*200); sample.set_editor_property('texture',textures[kind])
        sample.set_editor_property('sampler_type',{'color':unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,'normal':unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,'rough':unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR}[kind])
        link(scale,'',sample,'Coordinates')
        source=sample
        if kind=='color':
            tint=node(unreal.MaterialExpressionConstant3Vector,-600,3200); tint.set_editor_property('constant',unreal.LinearColor(.45,.65,.45,1))
            source=node(unreal.MaterialExpressionMultiply,-350,3200); link(sample,'RGB',source,'A'); link(tint,'',source,'B')
        blend=node(unreal.MaterialExpressionLinearInterpolate,-200,2600+i*200)
        link(original[i],'',blend,'A'); link(source,'R' if kind=='rough' else ('RGB' if kind=='normal' else ''),blend,'B'); link(alpha,'',blend,'Alpha')
        if not lib.connect_material_property(blend,'',prop): raise RuntimeError('Lawn output connection failed')
    errors=lib.recompile_material(material)
    if errors: raise RuntimeError(str(errors))
    if not assets.save_loaded_asset(material,False): raise RuntimeError('Could not save lawn material')
    return material
