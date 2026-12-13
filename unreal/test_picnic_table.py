"""Place one illustrative CC0 picnic table in an unsaved disposable map."""
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root / '.local'):
    raise RuntimeError('Use a disposable project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.MaterialEditingLibrary
folder = '/Game/ThirdPartyLocal/PolyHaven/PicnicTrial'
if assets.does_directory_exist(folder):
    raise RuntimeError('Trial assets already exist')
materials = {}
for part in ('top', 'bottom'):
    mat = tools.create_asset('M_' + part, folder, unreal.Material, unreal.MaterialFactoryNew())
    for index, (kind, prop, sampler) in enumerate((('diff', unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), ('nor_gl', unreal.MaterialProperty.MP_NORMAL, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL), ('rough', unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR), ('metal', unreal.MaterialProperty.MP_METALLIC, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR))):
        filename = f'wooden_picnic_table_{part}_{kind}_1k.png'
        task = unreal.AssetImportTask()
        task.filename = str(root / 'data/raw/polyhaven_wooden_picnic_table/textures' / filename)
        task.destination_path = folder
        task.destination_name = 'T_' + part + '_' + kind
        task.automated = True
        task.save = False
        tools.import_asset_tasks([task])
        texture = assets.load_asset(folder + '/' + task.destination_name)
        if not texture:
            raise RuntimeError('Missing texture ' + filename)
        if kind != 'diff':
            texture.set_editor_property('srgb', False)
        if kind == 'nor_gl':
            texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
            texture.set_editor_property('flip_green_channel', True)
        node = lib.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -450, 200 * index)
        node.set_editor_property('texture', texture)
        node.set_editor_property('sampler_type', sampler)
        if not lib.connect_material_property(node, 'RGB' if kind in ('diff', 'nor_gl') else 'R', prop):
            raise RuntimeError('Material connection failed')
    errors = lib.recompile_material(mat)
    if errors:
        raise RuntimeError(str(errors))
    materials[part] = mat
task = unreal.AssetImportTask()
task.filename = str(root / 'data/derived/polyhaven_wooden_picnic_table/picnic_table.fbx')
task.destination_path = folder
task.destination_name = 'SM_PicnicTable'
task.automated = True
task.save = False
options = unreal.FbxImportUI()
options.import_materials = False
options.import_textures = False
options.static_mesh_import_data.auto_generate_collision = False
task.options = options
tools.import_asset_tasks([task])
mesh = assets.load_asset(folder + '/SM_PicnicTable')
if not mesh:
    raise RuntimeError('Table mesh import failed')
for index, slot in enumerate(mesh.get_editor_property('static_materials')):
    name = str(slot.get_editor_property('imported_material_slot_name')).lower()
    part = 'bottom' if 'bottom' in name else 'top' if 'table' in name else None
    if not part:
        raise RuntimeError('Unexpected material slot ' + name)
    mesh.set_material(index, materials[part])
actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(25000, 12000, 235), unreal.Rotator(pitch=0, yaw=0, roll=0))
actor.set_actor_label('Illustrative picnic table trial')
actor.static_mesh_component.set_static_mesh(mesh)
actor.static_mesh_component.set_collision_profile_name('NoCollision')
print('PICNIC_TABLE_TRIAL_READY; unsaved and nonblocking')
