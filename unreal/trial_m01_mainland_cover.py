"""Add the reviewed canopy guide to a temporary copy of the mainland terrain material."""

import hashlib
import json
from pathlib import Path

import unreal


PROJECT = Path(__file__).resolve().parents[1] / '.local/FallRecoveryTrialM01MainlandCover'
BASE = '/Game/GeneratedLocal/M01ShoreTransitionQA/M_ParkLawn_CentralShore'
FOLDER = '/Game/GeneratedLocal/M01MainlandCoverQA'
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
LEVEL = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LIB = unreal.MaterialEditingLibrary


def guard():
    if Path(unreal.SystemLibrary.get_project_directory()).resolve() != PROJECT.resolve():
        raise RuntimeError('The mainland cover trial belongs only in its disposable project')


def node(material, expression, x, y, **properties):
    expression_type = getattr(unreal, 'MaterialExpression' + expression)
    result = LIB.create_material_expression(material, expression_type, x, y)
    assert result, expression_type
    for name, value in properties.items():
        result.set_editor_property(name, value)
    return result


def connect(source, destination, output='', input_name=''):
    if not LIB.connect_material_expressions(source, output, destination, input_name):
        raise RuntimeError(f'Terrain graph could not connect {source.get_name()} to {input_name}')


def import_guide(path):
    name = 'T_MainlandCanopyGuide'
    assert not ASSETS.does_asset_exist(FOLDER + '/' + name)
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = FOLDER
    task.destination_name = name
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = ASSETS.load_asset(FOLDER + '/' + name)
    assert texture
    texture.set_editor_property('srgb', False)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_GRAYSCALE)
    texture.set_editor_property('mip_gen_settings', unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    texture.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
    return texture


def configure(audit, receipt):
    guard()
    assert not LEVEL.is_in_play_in_editor()
    data = json.loads(Path(audit).read_text(encoding='utf-8'))
    mask_path = Path(audit).with_name('mainland_canopy.png')
    with mask_path.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == data['mask_sha256']
    assert data['zero_outer_edge_verified'] and data['matched_weak_height_blend_points'] >= 3
    assert data['nonzero_pixels_outside_valid_supported_dry_neighborhood'] == 0
    guide = import_guide(mask_path)
    destination = FOLDER + '/M_MainlandCoverTrial'
    assert not ASSETS.does_asset_exist(destination)
    material = ASSETS.duplicate_asset(BASE, destination)
    assert material
    expressions = LIB.get_material_expressions(material)
    old_sample, = [item for item in expressions if isinstance(item, unreal.MaterialExpressionTextureSample)
                   and item.get_editor_property('texture')
                   and item.get_editor_property('texture').get_name() == 'T_CanopySoft45']
    max_blend, = [item for item in expressions if isinstance(item, unreal.MaterialExpressionMax)
                  and old_sample in LIB.get_inputs_for_material_expression(material, item)]
    expected = {'MaterialExpressionLinearInterpolate_0', 'MaterialExpressionLinearInterpolate_1',
                'MaterialExpressionLinearInterpolate_2'}
    consumers = {item.get_name() for item in expressions
                 if max_blend in LIB.get_inputs_for_material_expression(material, item)}
    assert consumers == expected, consumers

    left, _, _, top = data['bounds_EN_m']
    width, height = data['texture_sample_span_m']
    position = node(material, 'WorldPosition', -1640, 6500)
    coords = node(material, 'Custom', -1420, 6500, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                  code=f'return (Position.xy - float2({left * 100:.1f}, {-top * 100:.1f})) '
                       f'/ float2({width * 100:.1f}, {height * 100:.1f});')
    assert LIB.add_custom_input(coords, 'Position') == 1
    connect(position, coords, input_name='Position')
    sample = node(material, 'TextureSample', -1200, 6500, texture=guide,
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    connect(coords, sample, input_name='Coordinates')
    floor = data['minimum_cover_height_UE_m'] * 100.
    full = data['full_cover_height_UE_m'] * 100.
    envelope = node(material, 'Custom', -920, 6500, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                    code=f'return Weight * smoothstep({floor:.1f}, {full:.1f}, Position.z);')
    assert LIB.add_custom_input(envelope, 'Weight') == 1
    assert LIB.add_custom_input(envelope, 'Position') == 2
    connect(sample, envelope, 'R', 'Weight')
    connect(position, envelope, input_name='Position')
    combined = node(material, 'Max', -640, 6500)
    connect(old_sample, combined, 'R', 'A')
    connect(envelope, combined, input_name='B')
    connect(combined, max_blend, input_name='B')
    assert combined in LIB.get_inputs_for_material_expression(material, max_blend)
    assert not LIB.recompile_material(material)
    unreal._m01_mainland_material = material
    with Path(receipt).open('x', encoding='utf-8') as stream:
        json.dump(dict(source=BASE, material=material.get_path_name(), changed_inputs=sorted(consumers),
                       temporary=True, mask_sha256=data['mask_sha256']), stream, indent=2)


def set_weight(scale):
    guard()
    assert scale in (1., .77) and not LEVEL.is_in_play_in_editor()
    trial = unreal._m01_mainland_material
    expression, = [node for node in LIB.get_material_expressions(trial)
                   if isinstance(node, unreal.MaterialExpressionCustom)
                   and 'Weight * smoothstep(' in node.get_editor_property('code')]
    original = expression.get_editor_property('code')
    _, height_gate = original.split('Weight * ', 1)
    expression.set_editor_property('code', f'return {scale:.2f} * Weight * {height_gate}')
    assert not LIB.recompile_material(trial)


def slot_inventory(actors):
    result = {}
    for actor in actors:
        if not isinstance(actor, unreal.StaticMeshActor):
            continue
        component = actor.static_mesh_component
        mesh = component.get_editor_property('static_mesh')
        if mesh:
            result[actor.get_actor_label()] = (component, mesh, list(component.get_materials()))
    return result


def assign(active, receipt=None):
    guard()
    assert not LEVEL.is_in_play_in_editor()
    inventory = slot_inventory(ACTORS.get_all_level_actors())
    if active:
        assert not hasattr(unreal, '_m01_mainland_restore')
        original = ASSETS.load_asset(BASE)
        trial = unreal._m01_mainland_material
        changed = {label: [i for i, value in enumerate(materials) if value == original]
                   for label, (_, _, materials) in inventory.items() if original in materials}
        assert changed['M01 Popoia material-only render trial'] == [0]
        assert {'SM_Shore_1m_Provisional', 'SM_Coast_1m_Provisional'} <= changed.keys()
        unreal._m01_mainland_restore = {label: (inventory[label][0], inventory[label][1],
                                              inventory[label][2], slots) for label, slots in changed.items()}
        for component, mesh, materials, slots in unreal._m01_mainland_restore.values():
            for slot in slots:
                component.set_material(slot, trial)
            assert component.get_editor_property('static_mesh') == mesh
            assert list(component.get_materials()) == [trial if i in slots else v for i, v in enumerate(materials)]
        if receipt:
            with Path(receipt).open('x', encoding='utf-8') as stream:
                json.dump(changed, stream, indent=2)
    elif hasattr(unreal, '_m01_mainland_restore'):
        for component, mesh, materials, slots in unreal._m01_mainland_restore.values():
            for slot in slots:
                component.set_material(slot, materials[slot])
            assert component.get_editor_property('static_mesh') == mesh and list(component.get_materials()) == materials
        del unreal._m01_mainland_restore
