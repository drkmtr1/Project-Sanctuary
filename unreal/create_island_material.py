"""Build a provisional rocky island material from local CC0 Poly Haven maps."""
import unreal


def create_island_material():
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    path='/Game/GeneratedLocal/Materials/M_IslandRockApprox'
    if assets.does_asset_exist(path):raise RuntimeError('Refusing to replace existing island material')
    lib=unreal.MaterialEditingLibrary
    m=unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_IslandRockApprox','/Game/GeneratedLocal/Materials',unreal.Material,unreal.MaterialFactoryNew())
    def node(cls,x,y):return lib.create_material_expression(m,cls,x,y)
    def link(a,o,b,i):
        if not lib.connect_material_expressions(a,o,b,i):raise RuntimeError('Failed expression link')
    def prop(a,o,p):
        if not lib.connect_material_property(a,o,p):raise RuntimeError('Failed material property')
    wp=node(unreal.MaterialExpressionWorldPosition,-1200,0);xy=node(unreal.MaterialExpressionComponentMask,-1000,0)
    for k,v in [('r',True),('g',True),('b',False),('a',False)]:xy.set_editor_property(k,v)
    link(wp,'',xy,'');uv=node(unreal.MaterialExpressionMultiply,-800,0);uv.set_editor_property('const_b',1/3000);link(xy,'',uv,'A')
    for row,(stem,p,sampler) in enumerate([('diff',unreal.MaterialProperty.MP_BASE_COLOR,unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
      ('nor_dx',unreal.MaterialProperty.MP_NORMAL,unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
      ('rough',unreal.MaterialProperty.MP_ROUGHNESS,unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)]):
        tex=assets.load_asset('/Game/ThirdPartyLocal/PolyHaven/AerialGrassRock/aerial_grass_rock_'+stem+'_2k')
        if not tex:raise RuntimeError('Missing island texture '+stem)
        s=node(unreal.MaterialExpressionTextureSample,-600,row*250);s.set_editor_property('texture',tex);s.set_editor_property('sampler_type',sampler);link(uv,'',s,'Coordinates')
        if stem=='diff':
            tint=node(unreal.MaterialExpressionConstant3Vector,-400,-250);tint.set_editor_property('constant',unreal.LinearColor(.48,.38,.27,1))
            color=node(unreal.MaterialExpressionMultiply,-200,0);link(s,'RGB',color,'A');link(tint,'',color,'B');prop(color,'',p)
        else:prop(s,'R' if stem=='rough' else 'RGB',p)
    errors=lib.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    assets.save_loaded_asset(m,False);return m
