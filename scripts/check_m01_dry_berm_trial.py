"""Compare the guarded dry-berm mesh in the isolated editor without saving assets."""

import argparse
import base64
import itertools
import json
import re
import shutil
import sys
import time

import numpy as np
import shapely

from check_m01_beach_traverse import LEVEL, PROJECT, digest
from fall_recovery_trial import Editor, ROOT

sys.path.insert(0, str(ROOT / 'pipeline'))
import audit_m01_dry_berm as sightlines
import build_m01_dry_berm_trial as trial


ACTOR = 'SM_Shore_1m_Provisional'
SAMPLE_TIME = 20.
VISIBILITY = 'ECC_VISIBILITY'
HALF_HEIGHT_M = .96


def test_geometry(report):
    base, faces = trial.terrain.coast.read_mesh(ROOT / report['input_mesh']['path'])
    changed, after_faces = trial.terrain.coast.read_mesh(ROOT / report['output']['path'])
    if not np.array_equal(faces, after_faces) or not np.array_equal(base[:, :2], changed[:, :2]):
        raise RuntimeError('Horizontal footprint and faces must match the installed geometry')
    changed_faces = np.abs(base[faces, 2] - changed[faces, 2]).max(axis=1) > .0005
    areas = shapely.polygons(base[faces, :2])
    modified = shapely.union_all(areas[changed_faces])
    nearby = shapely.dwithin(areas, modified, 8.)
    base_tri = base[faces[nearby]]
    trial_tri = changed[faces[nearby]]
    safe = (trial.terrain.face_grades(base_tri) < .84) & (trial.terrain.face_grades(trial_tri) < .84)
    safe &= (base_tri[:, :, 2].min(axis=1) > 1.50) & (trial_tri[:, :, 2].min(axis=1) > 1.50)
    footprint = shapely.union_all(areas[nearby][safe])
    tests = []
    for shoulder in report['local_grade_samples']:
        seed = np.asarray(shoulder['seed_east_north_m'])
        coords = [seed + [dx, dy] for dx, dy in itertools.product(np.arange(-4., 4.01, .75), repeat=2)]
        candidates = []
        for start, end in itertools.combinations(coords, 2):
            distance = np.linalg.norm(end - start)
            if not 3. <= distance <= 6.:
                continue
            line = shapely.LineString((start, end))
            if shapely.covers(footprint, line.buffer(.37)):
                hit = shapely.length(shapely.intersection(line, modified))
                if hit >= 1.:
                    candidates.append((hit, distance, start, end))
        if not candidates:
            raise RuntimeError(f'No capsule-wide moderate-grade crossing found at {seed}')
        hit, distance, start, end = max(candidates, key=lambda item: item[:2])
        tests.append({'start': start.tolist(), 'end': end.tolist(), 'distance_m': float(distance),
                      'changed_geometry_crossing_m': float(hit)})
    centers = base[faces].mean(axis=1)[:, :2]
    delta = np.abs(base[faces, 2] - changed[faces, 2]).mean(axis=1)
    selected = np.argsort(delta)[-20:]
    untouched = np.flatnonzero(nearby & ~changed_faces)[::45]
    points = centers[np.r_[selected, untouched]]
    elevations = [trial.terrain.candidate_triangle_heights(mesh, points)[:, 0] for mesh in (base_tri, trial_tri)]
    return tests, np.column_stack((points, *elevations)).tolist()


def required_editor_state(editor):
    editor.python(f'''
import unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve() == Path({str(PROJECT.parent)!r}).resolve()
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().startswith({LEVEL!r} + '.') and not level.is_in_play_in_editor()
def berm_component():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    mesh_actor, = [item for item in actors if item.get_actor_label() == {ACTOR!r}]
    return mesh_actor.static_mesh_component
unreal._berm_component = berm_component
assert berm_component().get_editor_property('static_mesh').get_name() == {trial.ASSET!r}
''')


def install_trial(editor, destination):
    path = f'/Game/GeneratedLocal/M01DryBermQA/{destination}'
    editor.python(f'''
import unreal
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
assert not assets.does_asset_exist({path!r})
c = unreal._berm_component()
original = c.get_editor_property('static_mesh')
assert original.get_name() == {trial.ASSET!r}
unreal._berm_original = original
unreal._berm_material = c.get_material(0)
t = unreal.AssetImportTask()
t.filename = {str(trial.DESTINATION / 'shore_1m.fbx')!r}
t.destination_path = '/Game/GeneratedLocal/M01DryBermQA'
t.destination_name = {destination!r}
t.automated = True
t.save = False
t.replace_existing = False
options = unreal.FbxImportUI()
options.import_materials = False
options.import_textures = False
options.static_mesh_import_data.auto_generate_collision = False
t.options = options
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
candidate = assets.load_asset({path!r})
assert candidate and candidate.get_name() == {destination!r}, t.get_editor_property('imported_object_paths')
body_setup = candidate.get_editor_property('body_setup')
body_setup.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
mesh_editor.set_nanite_settings(candidate, mesh_editor.get_nanite_settings(original), True)
c.set_static_mesh(candidate)
c.set_material(0, unreal._berm_material)
assert c.get_editor_property('static_mesh') == candidate
''')


def collision_traces(editor, output, points, rays):
    editor.python(f'''
import unreal, json
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
def trace(start, end):
    hit = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(*start), unreal.Vector(*end),
        unreal.TraceTypeQuery.{VISIBILITY}, True, [], unreal.DrawDebugTrace.NONE, True)
    if hit:
        fields = hit.to_dict()
        p, n = fields['location'], fields['impact_normal']
        actor = fields['hit_actor']
        if fields['blocking_hit']:
            return {{'actor': actor.get_actor_label() if actor else None, 'xyz': [p.x/100,-p.y/100,p.z/100],
                     'normal_xyz': [n.x,-n.y,n.z]}}
    return None
vertical = [trace([e*100,-n*100,1200.], [e*100,-n*100,-100.]) for e,n,*_ in {points!r}]
rays = [dict(label=label, pixel=pixel, hit=trace(s,e)) for label,pixel,s,e in {rays!r}]
with open({str(output)!r}, 'x', encoding='utf-8') as stream:
    json.dump(dict(vertical=vertical, visible_rays=rays), stream, indent=2)
''')
    return json.loads(output.read_text(encoding='utf-8'))


def place(editor, east, north, feet, yaw, pitch):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w,0)
pc = unreal.GameplayStatics.get_player_controller(w,0)
p.set_actor_location(unreal.Vector({east * 100.},{-north * 100.},{(feet + HALF_HEIGHT_M + .45) * 100.}), False, True)
pc.set_control_rotation(unreal.Rotator(pitch={pitch},yaw={yaw},roll=0.))
unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {SAMPLE_TIME}')
''')


def capture_views(editor, output, phase, views):
    for name, view in views.items():
        yaw = (view['grid_heading_deg'] - 90.) % 360.
        place(editor, view['E'], view['N'], view['feet'], yaw, view['pitch'])
        time.sleep(4)
        pose = output / f'{phase}-{name}-pose.json'
        editor.python(f'''
import unreal, json
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w,0)
c = unreal.GameplayStatics.get_player_camera_manager(w,0)
pos, rot = c.get_camera_location(), c.get_camera_rotation()
assert p.character_movement.is_moving_on_ground()
assert abs(pos.x/100.-{view['E']}) < .15 and abs(-pos.y/100.-{view['N']}) < .15
assert abs(pos.z/100.-{view['feet'] + view['eye']}) < .05
assert abs(((rot.yaw+90.)%360.)-{view['grid_heading_deg']}) < .1 and abs(rot.pitch-{view['pitch']}) < .1
assert abs(c.get_fov_angle()-{view['fov']}) < .1
with open({str(pose)!r}, 'x', encoding='utf-8') as stream:
    json.dump([pos.x/100,-pos.y/100,pos.z/100,(rot.yaw+90.)%360.,rot.pitch,c.get_fov_angle()], stream)
''')
        response, _ = editor.request('tools/call', {'name': 'call_tool', 'arguments': {
            'toolset_name': 'SceneCaptureToolset.SceneCaptureToolset', 'tool_name': 'CaptureGameViewport',
            'arguments': {'world': {'refPath': '/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},
                          'maxResolution': 1920}}})
        screenshot, = [item for item in response['content'] if item.get('type') == 'image']
        (output / f'{phase}-{name}.png').write_bytes(base64.b64decode(screenshot['data']))
        print(f'Captured {phase} {name}', flush=True)


def run_walks(editor, output, phase, walks):
    summaries = []
    for index, walk in enumerate(walks):
        start, end = np.asarray(walk['start']), np.asarray(walk['end'])
        vector = (end - start) / walk['distance_m']
        trace_path = output / f'{phase}-walk-{index + 1}.json'
        editor.python(f'''
import time, json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w,0)
x,y = {start[0] * 100.}, {-start[1] * 100.}
hit = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x,y,1200.), unreal.Vector(x,y,-100.),
    unreal.TraceTypeQuery.{VISIBILITY}, True, [p], unreal.DrawDebugTrace.NONE, True)
z = hit.to_dict()['location'].z
assert p.set_actor_location(unreal.Vector(x,y,z+140.),False,True)
''')
        time.sleep(2.5)
        editor.python(f'''
import time, json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w,0)
r = p.get_component_by_class(unreal.SanctuaryFallRecoveryComponent)
assert r and p.character_movement.is_moving_on_ground() and r.get_editor_property('recovery_count') == 0
direction = unreal.Vector({vector[0]}, {-vector[1]}, 0.)
frames = []
began = time.monotonic()
def drive(_):
    spot = p.get_actor_location()
    advance = ((spot.x/100.-{start[0]})*{vector[0]} + (-spot.y/100.-{start[1]})*{vector[1]})
    frames.append([spot.x/100.,-spot.y/100.,spot.z/100.-.96,p.character_movement.is_moving_on_ground(),
                   r.get_editor_property('recovery_count'),r.get_editor_property('recovery_unavailable'),advance])
    if advance < {walk['distance_m']} and time.monotonic()-began < 4.:
        p.add_movement_input(direction,1.,False)
    else:
        p.character_movement.stop_movement_immediately()
unreal._berm_walk_handle = unreal.register_slate_post_tick_callback(drive)
unreal._berm_walk_frames = frames
''')
        time.sleep(4.25)
        editor.python(f'''
import json, unreal
unreal.unregister_slate_post_tick_callback(unreal._berm_walk_handle)
with open({str(trace_path)!r}, 'x', encoding='utf-8') as stream:
    json.dump(unreal._berm_walk_frames, stream)
del unreal._berm_walk_frames
''')
        frames = np.asarray(json.loads(trace_path.read_text(encoding='utf-8')))
        progress = frames[:, 6].max()
        measured = (frames[:, :2] - start) @ np.array([-vector[1], vector[0]])
        if len(frames) < 25 or not frames[:, 3].all() or frames[:, 4:6].any() or progress < walk['distance_m'] - .12 or np.abs(measured).max() > .35:
            raise RuntimeError(f'{phase} short walk did not stay grounded and follow the local crossing: {trace_path}')
        summaries.append({**walk, 'sample_count': len(frames), 'progress_m': float(progress),
                          'max_cross_track_m': float(np.abs(measured).max()), 'minimum_feet_m': float(frames[:, 2].min())})
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8019)
    parser.add_argument('--baseline-from', help='Reuse completed fixed views and traces from a prior run')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_]+', args.run):
        parser.error('Use a new simple Unreal-compatible label')
    if args.baseline_from and not re.fullmatch(r'[a-zA-Z0-9_]+', args.baseline_from):
        parser.error('Use a simple prior run label')
    report = json.loads((trial.DESTINATION / 'audit.json').read_text(encoding='utf-8'))
    render = json.loads((trial.DESTINATION / 'export.json').read_text(encoding='utf-8'))
    if (report['status'] != 'passed numerical guards' or digest(ROOT / report['input_mesh']['path']) != report['input_mesh']['sha256']
            or digest(ROOT / report['output']['path']) != report['output']['sha256']
            or digest(trial.DESTINATION / 'shore_1m.fbx') != render['sha256']):
        raise RuntimeError('Numerical and FBX audits must match current files')
    initial = {project: digest(project) for project in [trial.route.MAP,
        ROOT / '.local/ProductionCheckE462/Content/GeneratedLocal/Maps/L_BeachPreview.umap']}
    if list(initial.values()) != [report['map_sha256']] * 2:
        raise RuntimeError('Expected the isolated captured maps')
    output = ROOT / f'reports/local/m01-dry-berm-{args.run}'
    views = json.loads(sightlines.CAPTURE.read_text(encoding='utf-8'))['views']
    views = {label: views[label] for label in sightlines.PIXELS}
    rays = []
    for label, pixels in sightlines.PIXELS.items():
        for pixel in pixels:
            origin, direction = sightlines.pixel_ray(views[label], pixel)
            rays.append((label, pixel, (origin * [100., -100., 100.]).tolist(),
                         ((origin + 150. * direction) * [100., -100., 100.]).tolist()))
    walks, points = test_geometry(report)
    print(f'Prepared {len(walks)} collision crossings and {len(points)} ground probes', flush=True)
    output.mkdir()
    editor = Editor(PROJECT, args.port)
    required_editor_state(editor)
    summary = {}
    try:
        for index, phase in enumerate(('baseline', 'trial')):
            if phase == 'trial':
                install_trial(editor, f'DryBerm_{args.run}')
                time.sleep(6)
            reused = phase == 'baseline' and args.baseline_from
            trace_output = output / f'{phase}-traces.json'
            if reused:
                prior = ROOT / f'reports/local/m01-dry-berm-{args.baseline_from}'
                names = [trace_output.name] + [f'{phase}-{name}{suffix}' for name in views for suffix in ('-pose.json', '.png')]
                for name in names:
                    shutil.copyfile(prior / name, output / name)
                traced = json.loads(trace_output.read_text(encoding='utf-8'))
            else:
                traced = collision_traces(editor, trace_output, points, rays)
            differences = [abs(hit['xyz'][2] - sample[2 + index]) if hit and hit['actor'] == ACTOR else np.inf
                           for sample, hit in zip(points, traced['vertical'], strict=True)]
            if max(differences) > .015:
                raise RuntimeError(f'{phase} runtime terrain differs from OBJ by {max(differences):.3f} m')
            editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
            time.sleep(7)
            try:
                if not reused:
                    capture_views(editor, output, phase, views)
                movement = run_walks(editor, output, phase, walks)
            finally:
                editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
                time.sleep(2)
            summary[phase] = {'maximum_runtime_mesh_elevation_error_m': max(differences), 'walks': movement}
    finally:
        editor.python('''
import unreal
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor()
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, 'r.Water.OverrideWavesTime -1')
if hasattr(unreal, '_berm_original'):
    component = unreal._berm_component()
    component.set_static_mesh(unreal._berm_original)
    component.set_material(0, unreal._berm_material)
    assert component.get_editor_property('static_mesh') == unreal._berm_original
    del unreal._berm_original
''')
    if any(digest(path) != old for path, old in initial.items()):
        raise RuntimeError('A saved map changed during the unsaved editor comparison')
    (output / 'summary.json').write_text(json.dumps({'passed': True, 'results': summary, 'map_sha256': report['map_sha256'],
        'limits': 'Sampled synthetic capsule walks and collision probes. Two fixed daytime views with waves frozen at 20 s. '
                  'Does not establish surf behavior, physical controls, full-coast collision or Shipping behavior.'}, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
