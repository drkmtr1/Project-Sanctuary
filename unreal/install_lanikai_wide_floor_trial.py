"""Install the wide-end Lanikai floor on the active disposable editor map.

Call ``install_lanikai_wide_floor_trial()`` from an editor Python session.
The result includes the three mesh objects so callers can reuse the same
imports on the second map. Asset and map saves are left to the caller.
"""

from pathlib import Path

import unreal


ROOT = Path(__file__).resolve().parents[1]
FLOOR_LABEL = 'Lanikai shallow floor trial'
OCEAN_LABEL = 'Native ocean - provisional'
LAND_LABELS = {
    'inset': 'SM_Lanikai_1m_Provisional',
    'corner': 'SM_Lanikai_Corner_Provisional',
}
FBX_SOURCES = {
    'inset': ('noaa_10335_lanikai_shore_smooth_experiment', 'lanikai_1m_inset_smooth'),
    'corner': ('noaa_10335_lanikai_shore_smooth_experiment', 'shore_corner_triangles_smooth'),
    'floor': ('noaa_10335_lanikai_shallow_floor_wide_ends_experiment', 'lanikai_shallow_floor'),
}
ASSET_FOLDER = '/Game/GeneratedLocal/NOAA/LanikaiWideFloorTrial'


def _import_trial_meshes(assets):
    imports = {}
    for key, (directory, stem) in FBX_SOURCES.items():
        source = ROOT / 'data/derived' / directory / f'{stem}.fbx'
        destination = f'{ASSET_FOLDER}/{stem}'
        if not source.is_file():
            raise FileNotFoundError(source)
        if assets.does_asset_exist(destination):
            raise RuntimeError(f'Trial asset already exists. Load it and pass it in meshes: {destination}')
        imports[key] = (source, stem, destination)

    tasks = []
    for source, stem, _ in imports.values():
        task = unreal.AssetImportTask()
        task.set_editor_property('filename', str(source))
        task.set_editor_property('destination_path', ASSET_FOLDER)
        task.set_editor_property('destination_name', stem)
        task.set_editor_property('automated', True)
        task.set_editor_property('save', False)
        options = unreal.FbxImportUI()
        options.set_editor_property('import_materials', False)
        options.set_editor_property('import_textures', False)
        options.static_mesh_import_data.set_editor_property('auto_generate_collision', False)
        task.set_editor_property('options', options)
        tasks.append(task)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    return {key: assets.load_asset(destination) for key, (_, _, destination) in imports.items()}


def _refresh_ocean(body):
    body.call_method('FillWaterZoneWithOcean')
    body.call_method('FillWaterZoneWithOcean')


def install_lanikai_wide_floor_trial(meshes=None):
    project = Path(unreal.SystemLibrary.get_project_directory()).resolve()
    disposable = (ROOT / '.local').resolve()
    main_project = (ROOT / 'unreal/Sanctuary').resolve()
    if project == main_project or project == disposable or not project.is_relative_to(disposable):
        raise RuntimeError('The Lanikai wide-floor trial requires a disposable project under .local')
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if editor.get_game_world() is not None:
        raise RuntimeError('End Play In Editor before installing the trial')

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_actors = actors.get_all_level_actors()
    if any(actor.get_actor_label() == FLOOR_LABEL for actor in level_actors):
        raise RuntimeError('A Lanikai floor trial is already present on the active map')
    oceans = [actor for actor in level_actors if actor.get_actor_label() == OCEAN_LABEL]
    if len(oceans) != 1 or not isinstance(oceans[0], unreal.WaterBodyOcean):
        raise RuntimeError('Expected one native provisional ocean on the active map')
    water_body = oceans[0].get_water_body_component()
    sand = assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx')
    if not sand:
        raise RuntimeError('Existing sand material is required')

    originals = {}
    for key, label in LAND_LABELS.items():
        matches = [actor for actor in level_actors if actor.get_actor_label() == label]
        if len(matches) != 1 or not isinstance(matches[0], unreal.StaticMeshActor):
            raise RuntimeError(f'Expected one static mesh actor named {label}')
        actor = matches[0]
        component = actor.static_mesh_component
        mesh = component.get_editor_property('static_mesh')
        material = component.get_material(0)
        collision = component.get_collision_enabled()
        if not mesh or mesh.get_name() != label or not material or component.get_num_materials() != 1:
            raise RuntimeError(f'Unexpected baseline terrain or material slots: {label}')
        if not actor.get_actor_enable_collision() or collision == unreal.CollisionEnabled.NO_COLLISION:
            raise RuntimeError(f'Unexpected baseline collision state: {label}')
        flag = mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag')
        originals[key] = (component, mesh, material, collision, str(component.get_collision_profile_name()), flag)

    if meshes is None:
        meshes = _import_trial_meshes(assets)
    if set(meshes) != set(FBX_SOURCES) or any(not isinstance(mesh, unreal.StaticMesh) for mesh in meshes.values()):
        raise RuntimeError('Expected inset, corner and floor StaticMesh assets')
    names = {mesh.get_path_name() for mesh in meshes.values()}
    if len(names) != len(meshes) or names & {info[1].get_path_name() for info in originals.values()}:
        raise RuntimeError('Pass distinct trial meshes rather than the original terrain assets')
    for key, mesh in meshes.items():
        if len(mesh.get_editor_property('static_materials')) != 1:
            raise RuntimeError(f'Expected one trial material slot: {key}')
        flag = originals[key][-1] if key in originals else unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag', flag)

    changed = []
    floor = None
    try:
        for key, original in originals.items():
            component, _, material, collision, profile, _ = original
            if not component.set_static_mesh(meshes[key]):
                raise RuntimeError(f'Could not set the trial terrain mesh: {key}')
            changed.append(original)
            component.set_material(0, material)
            if component.get_collision_enabled() != collision or str(component.get_collision_profile_name()) != profile:
                raise RuntimeError(f'Collision settings changed while replacing {key}')

        floor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
        if not floor:
            raise RuntimeError('Could not spawn the Lanikai floor actor')
        floor.set_actor_label(FLOOR_LABEL)
        component = floor.static_mesh_component
        component.set_editor_property('can_ever_affect_navigation', False)
        if not component.set_static_mesh(meshes['floor']):
            raise RuntimeError('Could not assign the Lanikai floor mesh')
        component.set_material(0, sand)
        component.set_collision_profile_name('BlockAll')
        component.set_cast_shadow(False)
        if component.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:
            raise RuntimeError('The Lanikai floor requires collision')
        _refresh_ocean(water_body)
    except Exception:
        if floor:
            actors.destroy_actor(floor)
        for component, mesh, material, _, _, _ in changed:
            component.set_static_mesh(mesh)
            component.set_material(0, material)
        raise

    print('LANIKAI_WIDE_FLOOR_TRIAL_INSTALLED')
    return {'meshes': meshes, 'floor': floor}
