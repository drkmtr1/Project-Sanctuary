"""Drive the audited one-way beach route in isolated PIE without saving assets."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import time

import numpy as np
import shapely

from fall_recovery_trial import Editor, ROOT


PROJECT = ROOT / '.local/FallRecoveryTrialV2/Sanctuary.uproject'
AUDIT = ROOT / 'reports/local/m01-beach-traverse-audit.json'
LEVEL = '/Game/GeneratedLocal/Maps/L_BeachPreview'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def collect_inventory(editor, output):
    if output.exists():
        raise FileExistsError(f'Refusing overwrite of {output}')
    editor.python(f'''
import json
import unreal
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().startswith({LEVEL!r}+'.') and not levels.is_in_play_in_editor()
rows = []
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
for actor in actors:
    if not isinstance(actor, unreal.StaticMeshActor):
        continue
    component = actor.static_mesh_component
    mesh = component.get_editor_property('static_mesh')
    if not mesh:
        continue
    p, r, scale = actor.get_actor_location(), actor.get_actor_rotation(), actor.get_actor_scale3d()
    centre, extent = actor.get_actor_bounds(False)
    body = mesh.get_editor_property('body_setup')
    rows.append(dict(label=actor.get_actor_label(), mesh=mesh.get_path_name(),
                     profile=str(component.get_collision_profile_name()),
                     pawn=str(component.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)),
                     collision_enabled=actor.get_actor_enable_collision(), mode=str(component.get_collision_enabled()),
                     body_collision=str(body.get_editor_property('collision_trace_flag')) if body else None,
                     location_cm=[p.x,p.y,p.z], rotation_deg=[r.pitch,r.yaw,r.roll], scale=[scale.x,scale.y,scale.z],
                     bounds_east_north_m=[(centre.x-extent.x)/100,-(centre.y+extent.y)/100,
                                          (centre.x+extent.x)/100,-(centre.y-extent.y)/100]))
with open({str(output)!r}, 'x', encoding='utf-8') as report:
    json.dump(dict(world=world.get_path_name(), actors=rows), report, indent=2)
''')
    print(output)


def route_script(vertices, duration):
    return f'''
import bisect
import json
import math
import time
import unreal

vertices = {vertices!r}
duration = {duration!r}
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pawn = unreal.GameplayStatics.get_player_character(world, 0)
recovery = pawn.get_component_by_class(unreal.SanctuaryFallRecoveryComponent)
assert recovery and recovery.get_editor_property('recovery_count') == 0
assert not recovery.get_editor_property('recovery_unavailable')
assert pawn.character_movement.is_moving_on_ground()
assert abs(pawn.character_movement.get_editor_property('max_walk_speed') - 450.0) < .01
half_height = pawn.capsule_component.get_scaled_capsule_half_height() / 100.
arc = [0.]
segments = []
for a, b in zip(vertices, vertices[1:]):
    dx, dn = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dn)
    assert length > .01
    segments.append((a, dx, dn, length))
    arc.append(arc[-1] + length)

class Traverse:
    def __init__(self):
        self.wall_start = time.monotonic()
        self.world_start = unreal.GameplayStatics.get_time_seconds(world)
        self.arc = 0.
        self.frames = []
        self.ended = False
        self.interruption = None

    def tick(self, _):
        if self.ended:
            return
        active = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if active != world or unreal.GameplayStatics.get_player_character(active, 0) != pawn:
            self.ended = True
            self.interruption = 'World or pawn changed during the traverse'
            return
        loc = pawn.get_actor_location()
        e, n = loc.x / 100., -loc.y / 100.
        world_s = unreal.GameplayStatics.get_time_seconds(world) - self.world_start
        wall_s = time.monotonic() - self.wall_start
        closest = None
        start_segment = max(0, bisect.bisect_right(arc, max(0., self.arc - 4.)) - 1)
        for i in range(start_segment, len(segments)):
            if arc[i] > self.arc + 15.:
                break
            a, dx, dn, length = segments[i]
            u = max(0., min(1., ((e - a[0]) * dx + (n - a[1]) * dn) / (length * length)))
            error = math.hypot(e - (a[0] + dx * u), n - (a[1] + dn * u))
            candidate = (error, arc[i] + length * u)
            if closest is None or candidate < closest:
                closest = candidate
        self.arc = closest[1]
        count = recovery.get_editor_property('recovery_count')
        unavailable = recovery.get_editor_property('recovery_unavailable')
        self.frames.append((wall_s, world_s, e, n, loc.z / 100. - half_height,
                            pawn.character_movement.is_moving_on_ground(), count, unavailable, self.arc, closest[0]))
        if count or unavailable:
            self.ended = True
            self.interruption = 'Native recovery or unavailable-ground state occurred'
            return
        if wall_s >= duration and world_s >= duration:
            self.ended = True
            return
        if self.arc >= arc[-1] - 5.:
            self.ended = True
            self.interruption = 'End of mapped corridor reached before target duration'
            return
        target = min(self.arc + 2.30, arc[-1])
        i = min(len(segments) - 1, bisect.bisect_right(arc, target) - 1)
        a, dx, dn, length = segments[i]
        u = (target - arc[i]) / length
        e_unit, n_unit = a[0] + dx * u - e, a[1] + dn * u - n
        speed = math.hypot(e_unit, n_unit)
        if speed > .01:
            pawn.add_movement_input(unreal.Vector(e_unit / speed, -n_unit / speed, 0.), 1.0, False)

unreal._sanctuary_traverse = Traverse()
unreal._sanctuary_traverse_callback = unreal.register_slate_post_tick_callback(unreal._sanctuary_traverse.tick)
'''


def check_runtime(editor, report, seconds, frame_path):
    editor.python(f'''
import unreal
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().startswith({LEVEL!r}+'.') and not level.is_in_play_in_editor()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
expected = {dict((item['actor'], item['asset']) for item in report['terrain_meshes'])!r}
for label, path in expected.items():
    matches = [actor for actor in actors if actor.get_actor_label() == label]
    assert len(matches) == 1 and matches[0].get_actor_enable_collision(), label
    assert matches[0].static_mesh_component.get_editor_property('static_mesh').get_path_name() == path, label
level.editor_request_begin_play()
''')
    try:
        time.sleep(5)
        start = report['waypoints_east_north_m'][0]
        z = report['start_ground_elevation_m']
        editor.python(f'''
import unreal
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pawn = unreal.GameplayStatics.get_player_character(world, 0)
assert pawn and pawn.get_component_by_class(unreal.SanctuaryFallRecoveryComponent)
pawn.set_actor_location(unreal.Vector({start[0] * 100}, {-start[1] * 100}, {(z + 2.) * 100}), False, True)
''')
        time.sleep(3)
        editor.python(route_script(report['waypoints_east_north_m'], seconds))
        for elapsed in range(0, int(seconds), 20):
            time.sleep(min(20., seconds - elapsed))
            print(f'Traverse test time elapsed {min(elapsed + 20., seconds):.0f} s', flush=True)
        time.sleep(4)
        editor.python(f'''
import json, unreal
traverse = unreal._sanctuary_traverse
unreal.unregister_slate_post_tick_callback(unreal._sanctuary_traverse_callback)
with open({str(frame_path)!r}, 'x', encoding='utf-8') as report:
    json.dump(dict(ended=traverse.ended, interruption=traverse.interruption,
                   columns=['wall_s','world_s','east_m','north_m','capsule_bottom_z_m',
                            'grounded','recoveries','unavailable','route_station_m','route_offset_m'],
                   frames=traverse.frames), report)
''')
        return json.loads(frame_path.read_text(encoding='utf-8'))
    finally:
        editor.python("unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")


def summarize(result, report, seconds):
    frames = np.array(result['frames'], dtype=float)
    if len(frames) < 10:
        raise RuntimeError('Insufficient movement frames')
    steps = np.linalg.norm(np.diff(frames[:, 2:4], axis=0), axis=1)
    arc_progress = np.diff(frames[:, 8])
    # A capsule disc centered anywhere in this band stays inside the certified dry footprint.
    swept_centre = shapely.LineString(report['waypoints_east_north_m']).buffer(
        report['centerline_clearance_m'] - report['capsule_radius_m'])
    measured = shapely.LineString(frames[:, 2:4])
    off_band_distance_m = measured.difference(swept_centre).length
    travelled = float(steps.sum())
    max_recovery_count = int(frames[:, 6].max())
    ungrounded = int((frames[:, 5] == 0).sum())
    min_feet = float(frames[:, 4].min())
    unavailable = bool(frames[:, 7].any())
    passed = (result['ended'] and not result['interruption'] and min(frames[-1, :2]) >= seconds
              and travelled >= 4.2 * seconds and not ungrounded and max_recovery_count == 0 and not unavailable
              and off_band_distance_m < .001 and float(frames[0, 9]) < .05
              and float(arc_progress.sum()) >= travelled * .975
              and min_feet > report['approximate_water_z_m'] + report['maximum_wave_envelope_m'])
    return {'passed': bool(passed), 'frame_count': len(frames), 'target_duration_s': seconds,
            'elapsed_wall_and_world_s': frames[-1, :2].tolist(), 'distance_m': travelled,
            'route_progress_m': float(arc_progress.sum()),
            'estimated_reverse_progress_m': float(-arc_progress[arc_progress < 0].sum()),
            'start_end_east_north_m': frames[[0, -1], 2:4].tolist(),
            'grounded_frames': len(frames) - ungrounded, 'ungrounded_frames': ungrounded,
            'min_capsule_bottom_m': min_feet, 'max_recovery_count': max_recovery_count,
            'recovery_unavailable': unavailable, 'interruption': result['interruption'],
            'measured_path_outside_certified_capsule_band_m': off_band_distance_m,
            'max_path_offset_m': float(frames[:, 9].max()), 'max_wall_frame_interval_s': float(np.diff(frames[:, 0]).max()),
            'max_position_step_m': float(steps.max()),
            'limitations': 'Windowless isolated PIE with synthetic movement, one initial placement, subsequent walking only. '
                           'Recorded samples plus centerline clearance do not certify collision between ticks, rendered shoreline, audio, physical input or package behavior.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8019)
    parser.add_argument('--seconds', type=float, default=181.)
    parser.add_argument('--run', default='pie')
    parser.add_argument('--inventory-only', action='store_true', help='Read isolated editor terrain and obstacle settings without starting PIE')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run) or not 0. < args.seconds <= 185.:
        raise RuntimeError('Use an independent local test name and the bounded traversal duration')
    if args.inventory_only:
        suffix = '' if args.run == 'pie' else f'-{args.run}'
        collect_inventory(Editor(PROJECT, args.port), ROOT / f'reports/local/m01-beach-traverse-runtime-sources{suffix}.json')
        return
    report = json.loads(AUDIT.read_text(encoding='utf-8'))
    if (report['status'] != 'passed numerical route audit'
            or report['horizontal_route_length_m'] < args.seconds * 4.5 + 6.):
        raise RuntimeError('The certified route cannot cover the requested one-way duration')
    map_file = ROOT / report['map']['path']
    expected_digest = report['map']['sha256']
    if PROJECT.parent not in map_file.parents or digest(map_file) != expected_digest:
        raise RuntimeError('The isolated saved map differs from the numerical audit')
    frame_file = ROOT / f'reports/local/m01-beach-traverse-{args.run}-frames.json'
    summary_file = ROOT / f'reports/local/m01-beach-traverse-{args.run}-summary.json'
    if frame_file.exists() or summary_file.exists():
        raise RuntimeError('Cannot overwrite a previous walk report')
    editor = Editor(PROJECT, args.port)
    raw = check_runtime(editor, report, args.seconds, frame_file)
    summary = dict(summarize(raw, report, args.seconds), map_sha256_after=digest(map_file), editor=editor.identity)
    with summary_file.open('x', encoding='utf-8') as stream:
        json.dump(summary, stream, indent=2)
        stream.write('\n')
    print(json.dumps(summary, indent=2))
    if not summary['passed'] or summary['map_sha256_after'] != expected_digest:
        raise RuntimeError('This run did not meet the route, continuity, dry ground or saved-map checks')


if __name__ == '__main__':
    main()
