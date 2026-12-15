"""Render and test several coast-wide shoulder samples in the unsaved disposable editor."""

import argparse
import json
import time
import re

import numpy as np
import shapely

import check_m01_dry_berm_trial as qa
import build_m01_coast_dry_shoulders_trial as build


def camera_plan(report):
    """Find dry, unchanged ground with a clear geometric line of sight to each sample."""
    base, faces = build.terrain.coast.read_mesh(qa.ROOT / report['input_mesh']['path'])
    revised, _ = build.terrain.coast.read_mesh(qa.ROOT / report['output']['path'])
    triangles = base[faces]
    polygons = shapely.polygons(triangles[:, :, :2])
    modified = (np.abs(base[faces, 2] - revised[faces, 2]) > 1e-6).any(axis=1)
    polar = np.radians(np.arange(0., 360., 10.))
    offsets = np.concatenate([r * np.column_stack((np.cos(polar), np.sin(polar))) for r in (8., 12., 16.)])
    result, rays = {}, []
    for index, site in enumerate(report['local_grade_samples'], start=1):
        xyz = triangles[site['target_face_indices'][0]].mean(axis=0)
        west, south = xyz[:2] - 20.
        east, north = xyz[:2] + 20.
        refs = shapely.intersects(polygons, shapely.box(west, south, east, north))
        local_triangles = triangles[refs]
        stable = (build.terrain.face_grades(local_triangles) < .40) & ~modified[refs]
        stable &= local_triangles[:, :, 2].min(axis=1) > 1.75
        dry_footprint = shapely.union_all(polygons[refs][stable])
        samples = xyz[:2] + offsets
        safe = shapely.covered_by(shapely.buffer(shapely.points(samples), .42), dry_footprint)
        samples = samples[safe]
        if not len(samples):
            raise RuntimeError(f'No unchanged dry camera footprint for {xyz[:2]}')
        feet = build.terrain.candidate_triangle_heights(local_triangles, samples)[:, 0] + .022
        choices = []
        for (e, n), floor in zip(samples, feet):
            camera = np.array([e, n, floor + 1.654])
            delta = xyz - camera
            distance = np.linalg.norm(delta)
            direction = delta / distance
            hits = qa.sightlines.hits(local_triangles, camera, direction)
            if not hits or abs(min(item[0] for item in hits) - distance) > .025:
                continue
            bearing = np.degrees(np.arctan2(delta[0], delta[1])) % 360.
            pitch = np.degrees(np.arctan2(delta[2], np.linalg.norm(delta[:2])))
            choices.append((distance, camera, bearing, pitch, floor, direction))
        if not choices:
            raise RuntimeError(f'Cannot frame the audited shoulder from unchanged dry terrain: {xyz[:2]}')
        distance, camera, bearing, pitch, floor, direction = min(choices, key=lambda item: item[0])
        name = f'shoulder-{index:02d}'
        result[name] = {'E': float(camera[0]), 'N': float(camera[1]), 'feet': float(floor), 'eye': 1.654,
                        'grid_heading_deg': float(bearing), 'pitch': float(pitch), 'fov': 90.,
                        'target_east_north_z_m': xyz.tolist(), 'distance_to_target_m': float(distance)}
        convert = np.array([100., -100., 100.])
        rays.append((name, [None, None], (camera * convert).tolist(), ((camera + direction * 25.) * convert).tolist()))
    return result, rays


def swap_in(editor, name, fbx):
    editor.python(f'''
import unreal
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
component = unreal._berm_component()
original = component.get_editor_property('static_mesh')
assert original.get_name() == 'SM_SharedShoreBlendTrial'
unreal._coast_original = original
unreal._coast_material = component.get_material(0)
t = unreal.AssetImportTask()
t.filename = {str(fbx)!r}
t.destination_path = '/Game/GeneratedLocal/M01CoastShoulderQA'
t.destination_name = {name!r}
t.automated = True
t.save = False
t.replace_existing = False
path = t.destination_path+'/'+t.destination_name
assert not assets.does_asset_exist(path)
opts = unreal.FbxImportUI()
opts.import_materials = False
opts.import_textures = False
opts.static_mesh_import_data.auto_generate_collision = False
t.options = opts
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
asset = assets.load_asset(path)
assert asset and asset.get_name() == {name!r}
asset.get_editor_property('body_setup').set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
meshes.set_nanite_settings(asset, meshes.get_nanite_settings(original), True)
component.set_static_mesh(asset)
component.set_material(0, unreal._coast_material)
assert component.get_editor_property('static_mesh') == asset
''')


def shadow_control(editor, output, view):
    qa.required_editor_state(editor)
    editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
    time.sleep(7)
    try:
        qa.capture_views(editor, output, 'lit', {'shoulder-03': view})
        editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'ShowFlag.DynamicShadows 0')
''')
        qa.capture_views(editor, output, 'no-dynamic-shadows', {'shoulder-03': view})
        editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'ShowFlag.DynamicShadows 2')
unreal.SystemLibrary.execute_console_command(w, 'viewmode unlit')
''')
        qa.capture_views(editor, output, 'unlit', {'shoulder-03': view})
    finally:
        editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w, 'ShowFlag.DynamicShadows 2')
unreal.SystemLibrary.execute_console_command(w, 'viewmode lit')
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime -1')
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
''')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8019)
    parser.add_argument('--plan-only', action='store_true')
    parser.add_argument('--shadow-control-from', help='Compare lighting for the saved baseline view from this earlier run')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_]+', args.run):
        parser.error('Use a new simple Unreal-compatible label')
    if args.shadow_control_from:
        if not re.fullmatch(r'[a-zA-Z0-9_]+', args.shadow_control_from) or args.plan_only:
            parser.error('Use a completed comparison label for the lighting diagnostic')
        source = qa.ROOT / f'reports/local/m01-coast-dry-shoulder-{args.shadow_control_from}/summary.json'
        prior = json.loads(source.read_text(encoding='utf-8'))
        if not prior['passed'] or qa.digest(build.audit.route.MAP) != prior['map_sha256']:
            raise RuntimeError('Lighting diagnostic requires an unchanged baseline and verified comparison')
        output = qa.ROOT / f'reports/local/m01-coast-dry-shoulder-{args.run}'
        output.mkdir()
        shadow_control(qa.Editor(qa.PROJECT, args.port), output, prior['views']['shoulder-03'])
        print(output)
        return
    report = json.loads((build.DESTINATION / 'audit.json').read_text(encoding='utf-8'))
    export = json.loads((build.DESTINATION / 'export.json').read_text(encoding='utf-8'))
    fbx = build.DESTINATION / 'shore_1m.fbx'
    if (report['status'] != 'passed numerical guards' or qa.digest(fbx) != export['fbx_sha256']
            or export['faces'] != report['candidate_mesh_face_count'] or export['vertices'] != report['candidate_mesh_vertices']
            or qa.digest(qa.ROOT / report['input_mesh']['path']) != report['input_mesh']['sha256']
            or qa.digest(qa.ROOT / report['output']['path']) != report['output']['sha256']):
        raise RuntimeError('The independent mesh and FBX must match the audit')
    views, rays = camera_plan(report)
    walks, points = qa.test_geometry(report)
    payload = {'views': views, 'walks': walks, 'planned_collision_probes': len(points)}
    if args.plan_only:
        print(json.dumps(payload, indent=2))
        return
    output = qa.ROOT / f'reports/local/m01-coast-dry-shoulder-{args.run}'
    output.mkdir()
    (output / 'plan.json').write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    saved_maps = [build.audit.route.MAP, qa.ROOT / '.local/ProductionCheckE462/Content/GeneratedLocal/Maps/L_BeachPreview.umap']
    if any(qa.digest(p) != report['map_sha256'] for p in saved_maps):
        raise RuntimeError('Both saved daytime maps must match audited identity')
    editor = qa.Editor(qa.PROJECT, args.port)
    qa.required_editor_state(editor)
    records = {}
    try:
        for index, phase in enumerate(('baseline', 'trial')):
            if phase == 'trial':
                swap_in(editor, f'CoastShoulders_{args.run}', fbx)
                time.sleep(6)
            traced = qa.collision_traces(editor, output / f'{phase}-traces.json', points, rays)
            dz = [abs(hit['xyz'][2] - p[index + 2]) if hit and hit['actor'] == qa.ACTOR else np.inf
                  for p, hit in zip(points, traced['vertical'], strict=True)]
            if max(dz) > .015 or any(not entry['hit'] or entry['hit']['actor'] != qa.ACTOR for entry in traced['visible_rays']):
                raise RuntimeError(f'{phase} has an unexpected runtime collision or visibility trace')
            if phase == 'baseline' and any(np.linalg.norm(np.array(entry['hit']['xyz']) - views[entry['label']]['target_east_north_z_m']) > .04
                                            for entry in traced['visible_rays']):
                raise RuntimeError('Baseline visibility differs from the intended target faces')
            editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
            time.sleep(7)
            try:
                qa.capture_views(editor, output, phase, views)
                movement = qa.run_walks(editor, output, phase, walks)
            finally:
                editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
                time.sleep(2)
            records[phase] = {'walks': movement, 'maximum_runtime_mesh_elevation_error_m': max(dz)}
    finally:
        editor.python('''
import unreal
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, 'r.Water.OverrideWavesTime -1')
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
if hasattr(unreal, '_coast_original'):
    c = unreal._berm_component()
    c.set_static_mesh(unreal._coast_original)
    c.set_material(0, unreal._coast_material)
    assert c.get_editor_property('static_mesh') == unreal._coast_original
    del unreal._coast_original
''')
    if any(qa.digest(p) != report['map_sha256'] for p in saved_maps):
        raise RuntimeError('An expected saved map checksum changed')
    (output / 'summary.json').write_text(json.dumps({'passed': True, 'measurements': records,
        'map_sha256': report['map_sha256'], 'views': views,
        'limits': 'Three fixed, daytime editor views, waves frozen at 20 s, synthetic sampled collision and movement. '
                  'No surf motion, visual approval, production install or packaged candidate.'}, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
