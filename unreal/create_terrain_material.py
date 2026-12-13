"""Create an approximate sand-to-grass terrain material in Unreal 5.9.

Elevation-only shading is artistic: it is not a land-cover classification.
The function refuses to replace any pre-existing material or imported texture.
"""
from pathlib import Path
import unreal


def create_terrain_material(root):
    root = Path(root)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    lib = unreal.MaterialEditingLibrary
    folder = '/Game/ThirdPartyLocal/PolyHaven/AerialGrassRock'
    material_path = '/Game/GeneratedLocal/Materials/M_TerrainHeightApprox'
    if assets.does_asset_exist(material_path):
        raise RuntimeError('Refusing to replace existing terrain material')
    grass = {}
    for key, stem in [('diff','aerial_grass_rock_diff_2k'),('normal','aerial_grass_rock_nor_dx_2k'),('rough','aerial_grass_rock_rough_2k')]:
        dest = folder+'/'+stem
        if assets.does_asset_exist(dest):raise RuntimeError('Refusing to replace '+dest)
        task=unreal.AssetImportTask();task.set_editor_property('filename',str(root/'data/raw/polyhaven_aerial_grass_rock'/(stem+'.jpg')))
        task.set_editor_property('destination_path',folder);task.set_editor_property('destination_name',stem)
        task.set_editor_property('automated',True);task.set_editor_property('save',True);asset_tools.import_asset_tasks([task])
        tex=assets.load_asset(dest)
        if not tex:raise RuntimeError('Texture import failed: '+dest)
        if key=='normal':tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
        if key!='diff':tex.set_editor_property('srgb',False)
        assets.save_loaded_asset(tex,False);grass[key]=tex
    sand={key:assets.load_asset('/Game/ThirdPartyLocal/PolyHaven/Sand03/'+stem) for key,stem in
          [('diff','sand_03_diff_2k'),('normal','sand_03_nor_dx_2k'),('rough','sand_03_rough_2k')]}
    if not all(sand.values()):raise RuntimeError('Sand textures are required')
    m=asset_tools.create_asset('M_TerrainHeightApprox','/Game/GeneratedLocal/Materials',unreal.Material,unreal.MaterialFactoryNew())
    def node(cls,x,y):return lib.create_material_expression(m,cls,x,y)
    def link(a,o,b,i):
        if not lib.connect_material_expressions(a,o,b,i):raise RuntimeError('Failed expression connection')
    def prop(a,o,p):
        if not lib.connect_material_property(a,o,p):raise RuntimeError('Failed property connection')
    wp=node(unreal.MaterialExpressionWorldPosition,-1600,0)
    xy=node(unreal.MaterialExpressionComponentMask,-1400,0)
    for k,v in [('r',True),('g',True),('b',False),('a',False)]:xy.set_editor_property(k,v)
    link(wp,'',xy,'')
    coords={}
    for row,(key,scale) in enumerate([('sand',0.005),('grass',1/3000)]):
        n=node(unreal.MaterialExpressionMultiply,-1200,row*150);n.set_editor_property('const_b',scale);link(xy,'',n,'A');coords[key]=n
    z=node(unreal.MaterialExpressionComponentMask,-1400,500)
    for k,v in [('r',False),('g',False),('b',True),('a',False)]:z.set_editor_property(k,v)
    link(wp,'',z,'')
    sub=node(unreal.MaterialExpressionSubtract,-1200,500);sub.set_editor_property('const_b',500);link(z,'',sub,'A')
    div=node(unreal.MaterialExpressionDivide,-1000,500);div.set_editor_property('const_b',1500);link(sub,'',div,'A')
    alpha=node(unreal.MaterialExpressionSaturate,-800,500);link(div,'',alpha,'')
    for row,(key,p,sampler) in enumerate([('diff',unreal.MaterialProperty.MP_BASE_COLOR,unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
       ('normal',unreal.MaterialProperty.MP_NORMAL,unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
       ('rough',unreal.MaterialProperty.MP_ROUGHNESS,unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)]):
        pair=[]
        for col,(group,textures) in enumerate([('sand',sand),('grass',grass)]):
            t=node(unreal.MaterialExpressionTextureSample,-800+col*250,row*250-500);t.set_editor_property('texture',textures[key]);t.set_editor_property('sampler_type',sampler);link(coords[group],'',t,'Coordinates');pair.append(t)
        blend=node(unreal.MaterialExpressionLinearInterpolate,-200,row*250-500)
        out='R' if key=='rough' else 'RGB';link(pair[0],out,blend,'A')
        if key=='diff':
            tint=node(unreal.MaterialExpressionConstant3Vector,-600,-800);tint.set_editor_property('constant',unreal.LinearColor(0.5,0.72,0.42,1))
            color=node(unreal.MaterialExpressionMultiply,-350,-800);link(pair[1],out,color,'A');link(tint,'',color,'B');link(color,'',blend,'B')
        else:link(pair[1],out,blend,'B')
        link(alpha,'',blend,'Alpha');prop(blend,'',p)
    errors=lib.recompile_material(m)
    if errors:raise RuntimeError('Material compilation failed: '+str(errors))
    assets.save_loaded_asset(m,False)
    return m
