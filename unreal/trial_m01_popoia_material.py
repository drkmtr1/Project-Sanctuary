"""Give the audited Popoiʻa component its own material section in an unsaved render clone."""

import hashlib
import json
from pathlib import Path

import unreal


LABEL = 'SM_Beach_5m_Cutout'
SOURCE = '/Game/GeneratedLocal/NOAA/Trial_ContinuousCoarse.Trial_ContinuousCoarse'
ROCK = '/Game/GeneratedLocal/Materials/M_IslandRockApprox.M_IslandRockApprox'
MARK = 'M01 Popoia material-only render trial'
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SCRIPT = unreal.GeometryScript_AssetUtils
QUERY = unreal.GeometryScript_MeshQueries
LIST = unreal.GeometryScript_List
SELECT = unreal.GeometryScript_MeshSelection
MATERIALS = unreal.GeometryScript_Materials


def source_actor():
    actor, = [item for item in ACTORS.get_all_level_actors() if item.get_actor_label() == LABEL]
    c = actor.static_mesh_component
    assert c.static_mesh.get_path_name() == SOURCE and actor.get_actor_enable_collision()
    assert not c.get_editor_property('hidden_in_game')
    assert max(abs(v) for v in c.get_world_location().to_tuple()) < .001
    assert max(abs(v - 1.) for v in c.get_world_scale().to_tuple()) < .00001
    x = actor.get_actor_rotation()
    assert max(abs(x.roll), abs(x.pitch), abs(x.yaw)) < .00001
    return actor


def mesh_data(mesh):
    dynamic = unreal.DynamicMesh()
    copy = unreal.GeometryScriptCopyMeshFromAssetOptions(
        apply_build_settings=False, request_tangents=True, use_build_scale=False)
    read = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=0)
    dynamic, outcome = SCRIPT.copy_mesh_from_static_mesh(mesh, dynamic, copy, read)
    assert outcome == unreal.GeometryScriptOutcomePins.SUCCESS
    return dynamic


def triangle_signatures(mesh):
    _, position_list, position_gaps = QUERY.get_all_vertex_positions(mesh, False)
    _, triangle_list, face_gaps = QUERY.get_all_triangle_indices(mesh, False)
    assert not position_gaps and not face_gaps
    vertices = [tuple(round(x * 100.) for x in v.to_tuple()) for v in LIST.convert_vector_list_to_array(position_list)]
    triangles = []
    for face in LIST.convert_triangle_list_to_array(triangle_list):
        a, b, c = vertices[face.x], vertices[face.y], vertices[face.z]
        triangles.append(min((a, b, c), (b, c, a), (c, a, b)))
    return triangles


def digest(triangles):
    return hashlib.sha256(str(sorted(triangles)).encode('ascii')).hexdigest()


def configure(audit_path, output):
    audit = json.loads(Path(audit_path).read_text(encoding='utf-8'))
    actor = source_actor()
    component = actor.static_mesh_component
    original = component.static_mesh
    terrain = component.get_material(0)
    rock = ASSETS.load_asset(ROCK)
    assert terrain and rock and terrain != rock and original.get_num_lods() == 1
    dynamic = mesh_data(original)
    before = triangle_signatures(dynamic)
    assert len(before) == audit['full_mesh_faces']
    low, high = audit['selection_EN_m']
    lower = unreal.Vector(low[0] * 100., -high[1] * 100., -1000.)
    upper = unreal.Vector(high[0] * 100., -low[1] * 100., 1000.)
    box = unreal.Box(min=lower, max=upper)
    kinds = unreal.GeometryScriptMeshSelectionType
    _, selection = SELECT.select_mesh_elements_in_box(dynamic, box, kinds.TRIANGLES, False, 3)
    _, indices, kind = SELECT.convert_mesh_selection_to_index_array(dynamic, selection)
    assert kind == kinds.TRIANGLES and len(indices) == audit['island_faces']
    expected = digest([before[index] for index in indices])
    full_digest = digest(before)
    MATERIALS.set_material_id_for_mesh_selection(dynamic, selection, 1)

    destination = '/Game/GeneratedLocal/M01PopoiaQA/SM_PopoiaMaterialTrial'
    assert not ASSETS.does_asset_exist(destination)
    clone = ASSETS.duplicate_asset(original.get_path_name().split('.')[0], destination)
    assert clone and clone != original
    options = unreal.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True, new_materials=[terrain, rock], new_material_slot_names=['Landscape', 'PopoiaRock'],
        use_original_vertex_order=True, enable_recompute_normals=False, enable_recompute_tangents=False)
    lod = unreal.GeometryScriptMeshWriteLOD(lod_index=0)
    _, outcome = SCRIPT.copy_mesh_to_static_mesh(dynamic, clone, options, lod, False)
    assert outcome == unreal.GeometryScriptOutcomePins.SUCCESS
    rebuilt = mesh_data(clone)
    after = triangle_signatures(rebuilt)
    _, labels, has_ids = MATERIALS.get_all_triangle_material_i_ds(rebuilt)
    labels = list(LIST.convert_index_list_to_array(labels))
    assert has_ids and set(labels) == {0, 1} and len(labels) == len(after)
    assert labels.count(1) == audit['island_faces'] and len(after) == len(before)
    assert digest(after) == full_digest
    assert digest([triangle for triangle, material in zip(after, labels) if material == 1]) == expected
    assert [clone.get_material(0), clone.get_material(1)] == [terrain, rock]
    unreal._m01_popoia = (clone, terrain, rock)
    with Path(output).open('x', encoding='utf-8') as stream:
        json.dump({'source_mesh': SOURCE, 'mesh_digest': full_digest, 'island_digest': expected,
                   'clone_faces': len(after), 'island_faces': labels.count(1),
                   'whole_mesh_winding_and_positions_equal_at_0_01_cm': True,
                   'terrain_material': terrain.get_path_name(), 'rock_material': rock.get_path_name()}, stream, indent=2)


def visible_variant(mode):
    original = source_actor()
    clone, terrain, rock = unreal._m01_popoia
    component = original.static_mesh_component
    assert component.get_material(0) == terrain
    assert not [item for item in ACTORS.get_all_level_actors() if item.get_actor_label() == MARK]
    render_actor = ACTORS.spawn_actor_from_class(
        unreal.StaticMeshActor, original.get_actor_location(), original.get_actor_rotation())
    render_actor.set_actor_label(MARK)
    visual = render_actor.static_mesh_component
    visual.set_static_mesh(clone)
    visual.set_cast_shadow(component.get_editor_property('cast_shadow'))
    visual.set_material(0, terrain)
    visual.set_material(1, rock if mode == 'rock' else terrain)
    visual.set_collision_profile_name('NoCollision')
    visual.set_editor_property('can_ever_affect_navigation', False)
    render_actor.set_actor_enable_collision(False)
    original.set_actor_hidden_in_game(True)
    assert original.get_actor_enable_collision() and not render_actor.get_actor_enable_collision()


def restore():
    for actor in ACTORS.get_all_level_actors():
        if actor.get_actor_label() == MARK:
            ACTORS.destroy_actor(actor)
        elif actor.get_actor_label() == LABEL:
            actor.set_actor_hidden_in_game(False)
    source_actor()
