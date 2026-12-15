"""Blend the audited C-CAP scrub section on an in-memory Popoiʻa render clone."""

import hashlib
import json
from pathlib import Path
import runpy

import unreal


ROCK_TRIAL = runpy.run_path(str(Path(__file__).with_name('trial_m01_popoia_material.py')))
ASSETS = ROCK_TRIAL['ASSETS']
FOLDER = '/Game/GeneratedLocal/M01PopoiaScrubQA'
TINT = (.18, .30, .14)
MAX_BLEND = .90


def import_mask(path):
    destination = FOLDER + '/T_PopoiaScrubFeather'
    assert not ASSETS.does_asset_exist(destination)
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = FOLDER
    task.destination_name = 'T_PopoiaScrubFeather'
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = ASSETS.load_asset(destination)
    assert texture
    texture.set_editor_property('srgb', False)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_GRAYSCALE)
    texture.set_editor_property('mip_gen_settings', unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    texture.set_editor_property('address_x', unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y', unreal.TextureAddress.TA_CLAMP)
    return texture


def make_material(rock, texture, bounds):
    lib = unreal.MaterialEditingLibrary
    destination = FOLDER + '/M_PopoiaScrubApprox'
    assert not ASSETS.does_asset_exist(destination)
    material = ASSETS.duplicate_asset(rock.get_path_name().split('.')[0], destination)
    assert material
    diffuse = lib.get_material_property_input_node(material, unreal.MaterialProperty.MP_BASE_COLOR)
    assert isinstance(diffuse, unreal.MaterialExpressionMultiply)
    left, rock_tint = lib.get_inputs_for_material_expression(material, diffuse)
    assert isinstance(left, unreal.MaterialExpressionTextureSample)
    assert isinstance(rock_tint, unreal.MaterialExpressionConstant3Vector)
    original = rock_tint.get_editor_property('constant')
    assert max(abs(a - b) for a,b in zip((original.r, original.g, original.b), (.48, .38, .27))) < 1.e-5

    def node(expression, x, y):
        return lib.create_material_expression(material, expression, x, y)

    def connect(src, output, dst, name):
        assert lib.connect_material_expressions(src, output, dst, name), name

    west, south, east, north = bounds
    assert east - west == north - south
    pos = node(unreal.MaterialExpressionWorldPosition, -1720, 650)
    xy = node(unreal.MaterialExpressionComponentMask, -1510, 650)
    xy.set_editor_property('r', True)
    xy.set_editor_property('g', True)
    xy.set_editor_property('b', False)
    xy.set_editor_property('a', False)
    connect(pos, '', xy, '')
    origin = node(unreal.MaterialExpressionConstant2Vector, -1510, 820)
    origin.set_editor_property('r', west * 100.)
    origin.set_editor_property('g', -north * 100.)
    delta = node(unreal.MaterialExpressionSubtract, -1290, 650)
    connect(xy, '', delta, 'A')
    connect(origin, '', delta, 'B')
    scale = node(unreal.MaterialExpressionMultiply, -1110, 650)
    scale.set_editor_property('const_b', 1. / (100. * (east - west)))
    connect(delta, '', scale, 'A')
    sample = node(unreal.MaterialExpressionTextureSample, -900, 650)
    sample.set_editor_property('texture', texture)
    sample.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    connect(scale, '', sample, 'Coordinates')
    weight = node(unreal.MaterialExpressionMultiply, -650, 650)
    weight.set_editor_property('const_b', MAX_BLEND)
    connect(sample, 'R', weight, 'A')
    tint = node(unreal.MaterialExpressionConstant3Vector, -650, 810)
    tint.set_editor_property('constant', unreal.LinearColor(*TINT, 1.))
    blend = node(unreal.MaterialExpressionLinearInterpolate, -400, 650)
    connect(rock_tint, '', blend, 'A')
    connect(tint, '', blend, 'B')
    connect(weight, '', blend, 'Alpha')
    connect(blend, '', diffuse, 'B')
    errors = lib.recompile_material(material)
    assert not errors, errors
    return material


def configure(scrub_path, output):
    data = json.loads(Path(scrub_path).read_text(encoding='utf-8'))
    mask_path = Path(scrub_path).with_name('popoia_scrub_feather.png')
    with mask_path.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == data['mask_sha256']
    assert data['pixels_outside_selected_component_with_nonzero_weight'] == 0
    assert data['pixels_inside_zero_band_with_nonzero_weight'] == 0

    rock_clone, terrain, rock = unreal._m01_popoia
    mesh = ROCK_TRIAL['mesh_data'](rock_clone)
    triangles = ROCK_TRIAL['triangle_signatures'](mesh)
    digest = ROCK_TRIAL['digest']
    previous = data['previous_native_geometry']
    assert digest(triangles) == previous['mesh_digest']
    materials, lists = ROCK_TRIAL['MATERIALS'], ROCK_TRIAL['LIST']
    _, labels, valid = materials.get_all_triangle_material_i_ds(mesh)
    labels = list(lists.convert_index_list_to_array(labels))
    assert valid and labels.count(1) == data['island_faces'] and set(labels) == {0, 1}
    def key(triangle):
        return tuple(sorted(tuple(round(component / 10) for component in vertex) for vertex in triangle))

    eligible = {key(face): tuple(sorted(tuple(vertex) for vertex in face))
                for face in data['scrub_face_signatures_ue_cm_0_01']}
    island_indices = [i for i,label in enumerate(labels) if label == 1]
    assert len({key(triangles[i]) for i in island_indices}) == len(island_indices)
    scrub_indices = [i for i in island_indices if key(triangles[i]) in eligible]
    assert len(scrub_indices) == len(eligible) == data['scrub_faces'], (len(scrub_indices), len(eligible))
    max_delta = max(abs(a - b) for i in scrub_indices
                    for first, second in zip(sorted(triangles[i]), eligible[key(triangles[i])])
                    for a, b in zip(first, second))
    assert max_delta <= 5, ('Source to native face match exceeds 0.05 cm', max_delta)
    exact_native_scrub = {tuple(sorted(triangles[i])) for i in scrub_indices}
    selected = lists.convert_array_to_index_list(scrub_indices, unreal.GeometryScriptIndexType.TRIANGLE)
    materials.set_material_id_on_triangles(mesh, selected, 2)

    texture = import_mask(mask_path)
    scrub = make_material(rock, texture, data['mask_bounds_EN_m'])
    destination = FOLDER + '/SM_PopoiaScrubTrial'
    assert not ASSETS.does_asset_exist(destination)
    clone = ASSETS.duplicate_asset(ROCK_TRIAL['SOURCE'].split('.')[0], destination)
    options = unreal.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True, new_materials=[terrain, rock, scrub],
        new_material_slot_names=['Landscape', 'PopoiaRock', 'PopoiaScrub'],
        use_original_vertex_order=True, enable_recompute_normals=False, enable_recompute_tangents=False)
    _, outcome = ROCK_TRIAL['SCRIPT'].copy_mesh_to_static_mesh(
        mesh, clone, options, unreal.GeometryScriptMeshWriteLOD(lod_index=0), False)
    assert outcome == unreal.GeometryScriptOutcomePins.SUCCESS
    rebuilt = ROCK_TRIAL['mesh_data'](clone)
    after = ROCK_TRIAL['triangle_signatures'](rebuilt)
    _, ids, valid = materials.get_all_triangle_material_i_ds(rebuilt)
    ids = list(lists.convert_index_list_to_array(ids))
    assert valid and set(ids) == {0, 1, 2} and len(after) == len(ids) == len(triangles)
    assert digest(after) == previous['mesh_digest']
    assert digest([t for t,i in zip(after,ids) if i != 0]) == previous['island_digest']
    assert {tuple(sorted(t)) for t,i in zip(after,ids) if i == 2} == exact_native_scrub
    assert ids.count(2) == data['scrub_faces'] and ids.count(1) + ids.count(2) == data['island_faces']
    assert [clone.get_material(i) for i in range(3)] == [terrain, rock, scrub]
    unreal._m01_popoia_scrub = (clone, terrain, rock, scrub)
    with Path(output).open('x', encoding='utf-8') as stream:
        json.dump({'mesh_digest': previous['mesh_digest'], 'island_digest': previous['island_digest'],
                   'scrub_faces': ids.count(2), 'rock_faces': ids.count(1), 'total_faces': len(ids),
                   'scrub_face_support_verified': True, 'mask_sha256': data['mask_sha256'],
                   'max_source_to_native_coordinate_difference_cm': max_delta / 100.,
                   'scrub_material': scrub.get_path_name(), 'rock_material': rock.get_path_name(),
                   'texture_filtering': 'linear grayscale, mips averaged, U/V clamp',
                   'tint_linear_rgb': TINT, 'max_blend': MAX_BLEND}, stream, indent=2)


def visible_variant(mode):
    saved = unreal._m01_popoia
    clone, terrain, rock, scrub = unreal._m01_popoia_scrub
    unreal._m01_popoia = (clone, terrain, rock)
    try:
        ROCK_TRIAL['visible_variant']('rock')
    finally:
        unreal._m01_popoia = saved
    render_actor, = [a for a in ROCK_TRIAL['ACTORS'].get_all_level_actors()
                     if a.get_actor_label() == ROCK_TRIAL['MARK']]
    expected = scrub if mode == 'scrub' else rock
    render_actor.static_mesh_component.set_material(2, expected)
    assert render_actor.static_mesh_component.get_material(2) == expected
