"""Import and place one illustrative Poly Haven tree in a disposable map."""
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root / '.local'):
    raise RuntimeError('Use a disposable project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.MaterialEditingLibrary
folder = '/Game/ThirdPartyLocal/PolyHaven/IslandTree02Trial'
texture_dir = root / 'data/raw/polyhaven_island_tree_02/textures'
textures = {}
for group, names in {
    'trunk': ('diff_1k.jpg', 'nor_gl_1k.exr', 'rough_1k.exr'),
    'branches': ('branches_diff_1k.png', 'branches_nor_gl_1k.png', 'branches_rough_1k.png'),
    'leaves': ('leaves_diff_1k.png', 'leaves_nor_gl_1k.png', 'leaves_rough_1k.png'),
}.items():
    for kind, suffix in zip(('diff','normal','rough'), names):
        name = 'T_' + group + '_' + kind
        if assets.does_asset_exist(folder + '/' + name):
            raise RuntimeError('Refusing to overwrite ' + name)
        task = unreal.AssetImportTask()
        task.filename = str(texture_dir / ('island_tree_02_' + suffix))
        task.destination_path = folder
        task.destination_name = name
        task.automated = True
        task.save = False
        tools.import_asset_tasks([task])
        tex = assets.load_asset(folder + '/' + name)
        if not tex:
            raise RuntimeError('Texture import failed: ' + name)
        if kind == 'normal':
            tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property('flip_green_channel', True)
        if kind != 'diff':
            tex.set_editor_property('srgb', False)
        textures[group,kind] = tex
materials = {}
for group in ('trunk', 'branches', 'leaves'):
    name = 'M_' + group
    if assets.does_asset_exist(folder + '/' + name):
        raise RuntimeError('Existing tree material')
    material = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    if group == 'leaves':
        material.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
        material.set_editor_property('two_sided', True)
        material.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    for index, (kind, prop, sampler) in enumerate((
        ('diff', unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ('normal', unreal.MaterialProperty.MP_NORMAL, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ('rough', unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR))):
        sample = lib.create_material_expression(material, unreal.MaterialExpressionTextureSample, -500, index * 220)
        sample.set_editor_property('texture', textures[group,kind])
        sample.set_editor_property('sampler_type', sampler)
        if not lib.connect_material_property(sample, 'R' if kind == 'rough' else 'RGB', prop):
            raise RuntimeError('Tree material connection failed')
        if group == 'leaves' and kind == 'diff':
            if not lib.connect_material_property(sample, 'A', unreal.MaterialProperty.MP_OPACITY_MASK):
                raise RuntimeError('Leaf alpha connection failed')
            lib.connect_material_property(sample, 'RGB', unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    errors = lib.recompile_material(material)
    if errors:
        raise RuntimeError(str(errors))
    materials[group] = material
task = unreal.AssetImportTask()
task.filename = str(root / 'data/derived/polyhaven_island_tree_02/island_tree_02_lod1.fbx')
task.destination_path = folder
task.destination_name = 'SM_IslandTree02_Trial'
task.automated = True
task.save = False
options = unreal.FbxImportUI()
options.import_materials = False
options.import_textures = False
options.static_mesh_import_data.auto_generate_collision = False
task.options = options
tools.import_asset_tasks([task])
mesh = assets.load_asset(folder + '/SM_IslandTree02_Trial')
if not mesh:
    raise RuntimeError('Tree mesh import failed')
for index, slot in enumerate(mesh.get_editor_property('static_materials')):
    name = str(slot.material_slot_name).lower()
    group = 'leaves' if 'leaves' in name else 'branches' if 'branches' in name else 'trunk' if 'island_tree_02' in name else None
    if not group:
        raise RuntimeError('Unknown tree slot ' + name)
    mesh.set_material(index, materials[group])
actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(23360, 8061, 276), unreal.Rotator(0, 53, 0))
actor.set_actor_label('Illustrative coastal tree experiment')
actor.static_mesh_component.set_static_mesh(mesh)
actor.static_mesh_component.set_collision_profile_name('NoCollision')
print('ISLAND_TREE_TRIAL_READY; unsaved map; collision disabled')
