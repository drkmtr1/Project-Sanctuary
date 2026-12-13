"""Import CC0 coconut palm assets for a provisional local placement test."""
from pathlib import Path
import unreal


def create_coconut_palm(root):
    root=Path(root);assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);tools=unreal.AssetToolsHelpers.get_asset_tools();lib=unreal.MaterialEditingLibrary
    folder='/Game/ThirdPartyLocal/FreeGame3D/CoconutPalm';meshpath=folder+'/SM_CoconutPalm_Approx'
    if assets.does_asset_exist(meshpath):raise RuntimeError('Refusing to replace existing palm mesh')
    source=root/'data/raw/freegame3d_nature_palm_kit/extracted/Textures'
    textures={}
    for group in ('Bark-PCO','LeafAtlas'):
        for kind in ('BaseColor','Normal','ORM'):
            name='T_nature-palm-kit_tree-coconut-palm-'+group+'_'+kind
            if assets.does_asset_exist(folder+'/'+name):raise RuntimeError('Existing palm texture')
            task=unreal.AssetImportTask();task.set_editor_property('filename',str(source/(name+'.png')));task.set_editor_property('destination_path',folder);task.set_editor_property('destination_name',name);task.set_editor_property('automated',True);task.set_editor_property('save',True);tools.import_asset_tasks([task])
            tex=assets.load_asset(folder+'/'+name)
            if not tex:raise RuntimeError('Palm texture import failed: '+name)
            if kind=='Normal':tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP);tex.set_editor_property('flip_green_channel',True)
            if kind!='BaseColor':tex.set_editor_property('srgb',False)
            if group=='LeafAtlas':tex.set_editor_property('address_x',unreal.TextureAddress.TA_CLAMP);tex.set_editor_property('address_y',unreal.TextureAddress.TA_CLAMP)
            assets.save_loaded_asset(tex,False);textures[(group,kind)]=tex
    materials={}
    for group in ('Bark-PCO','LeafAtlas'):
        name='M_Coconut_'+('Leaf' if group=='LeafAtlas' else 'Bark')
        if assets.does_asset_exist(folder+'/'+name):raise RuntimeError('Existing palm material')
        m=tools.create_asset(name,folder,unreal.Material,unreal.MaterialFactoryNew())
        if group=='LeafAtlas':
            m.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED);m.set_editor_property('two_sided',True)
            m.set_editor_property('opacity_mask_clip_value',0.5)
            m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        for row,(kind,prop,sampler) in enumerate([('BaseColor',unreal.MaterialProperty.MP_BASE_COLOR,unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),('Normal',unreal.MaterialProperty.MP_NORMAL,unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),('ORM',unreal.MaterialProperty.MP_ROUGHNESS,unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)]):
            n=lib.create_material_expression(m,unreal.MaterialExpressionTextureSample,-450,row*250);n.set_editor_property('texture',textures[(group,kind)]);n.set_editor_property('sampler_type',sampler)
            if not lib.connect_material_property(n,'G' if kind=='ORM' else 'RGB',prop):raise RuntimeError('Palm material connection failed')
            if group=='LeafAtlas' and kind=='BaseColor':
                lib.connect_material_property(n,'A',unreal.MaterialProperty.MP_OPACITY_MASK)
                lib.connect_material_property(n,'RGB',unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        errors=lib.recompile_material(m)
        if errors:raise RuntimeError('Palm material compile failed '+str(errors))
        assets.save_loaded_asset(m,False);materials[group]=m
    task=unreal.AssetImportTask();task.set_editor_property('filename',str(root/'data/derived/freegame3d_nature_palm_kit/coconut_palm.fbx'));task.set_editor_property('destination_path',folder);task.set_editor_property('destination_name','SM_CoconutPalm_Approx');task.set_editor_property('automated',True);task.set_editor_property('save',True)
    ui=unreal.FbxImportUI();ui.set_editor_property('import_materials',False);ui.set_editor_property('import_textures',False);ui.static_mesh_import_data.set_editor_property('combine_meshes',True);ui.static_mesh_import_data.set_editor_property('auto_generate_collision',False);task.set_editor_property('options',ui);tools.import_asset_tasks([task])
    mesh=assets.load_asset(meshpath)
    if not mesh:raise RuntimeError('Palm mesh import failed')
    slots=mesh.get_editor_property('static_materials')
    if len(slots)!=2:raise RuntimeError('Unexpected palm material slots: '+str(len(slots)))
    for i,slot in enumerate(slots):
        group='LeafAtlas' if 'LeafAtlas' in str(slot.material_slot_name) else 'Bark-PCO' if 'Bark' in str(slot.material_slot_name) else None
        if not group:raise RuntimeError('Unknown palm slot '+str(slot.material_slot_name))
        mesh.set_material(i,materials[group])
    assets.save_loaded_asset(mesh,False)
    return mesh
