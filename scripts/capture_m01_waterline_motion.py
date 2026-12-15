"""Record unpaused waves at fixed cameras in the isolated M01 Daylight50 candidate."""

import argparse
import base64
from contextlib import contextmanager
import json
import re
import struct
import subprocess
import time

from capture_m01_packaged_beach_views import digest
from check_m01_daylight_route import REPORTS, load
from fall_recovery_trial import Editor
from stage_m01_daylight_50 import TARGET, hashes, write_json


TOOLSET = 'SceneCaptureToolset.SceneCaptureToolset'
EXPECTED_DAY = '4959bdef292018e19aa30633308a16fc927c21a2a69432fe4cd7858cce5bdc09'
EXPECTED_MORNING = '124303359bfbe9bd4e6bb11e55e2d0ea2b22f8b927d88fdc65289e7a064679f5'
VIEWS = {
    'owner-e216': ('day', 216., -17., 98., -25.),
    'contact-e216': ('day', 216., -17., 0., -20.),
    'e176-shallows': ('day', 176., 19., 109., -24.),
    'e462-east': ('day', 462., -139., 86., -12.),
    'e145-morning': ('morning', 145., 39., 0., -14.),
}
DEFAULT_VIEWS = tuple(VIEWS)
VIEWS['owner-e216-down'] = ('day', 216., -17., 98., -33.)


@contextmanager
def play(editor, scene):
    load(editor, scene)
    for attempt in range(5):
        try:
            editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
            break
        except RuntimeError as error:
            if 'Not run: the Unreal Editor is running a slow task' not in str(error) or attempt == 4:
                raise
            time.sleep(2.)
    time.sleep(7.)
    try:
        yield
    finally:
        editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
if w:
    unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime -1')
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
''')
        time.sleep(2.)


def camera_and_waves(editor, output, view, scene_view):
    _, east, north, heading, pitch = scene_view
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w, 0)
pc = unreal.GameplayStatics.get_player_controller(w, 0)
movement = p.character_movement
movement.stop_movement_immediately()
p.set_actor_enable_collision(True)
movement.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
assert p.set_actor_location(unreal.Vector({east*100.}, {-north*100.}, 400.), False, True)
pc.set_control_rotation(unreal.Rotator(pitch={pitch}, yaw={(heading-90.) % 360.}, roll=0.))
unreal.SystemLibrary.execute_console_command(w, 'r.Water.OverrideWavesTime -1')
''')
    time.sleep(3.)
    first = output / f'{view}-initial.json'
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w, 0)
camera = unreal.GameplayStatics.get_player_camera_manager(w, 0)
pos = camera.get_camera_location()
with open({str(first)!r}, 'x', encoding='utf-8') as stream:
    json.dump(dict(camera=[pos.x/100., -pos.y/100., pos.z/100.], grounded=p.character_movement.is_moving_on_ground()), stream)
''')
    initial = json.loads(first.read_text(encoding='utf-8'))
    # Position is held independent of physics. Where normal placement settles nearby, keep its eye height.
    eye_z = initial['camera'][2] if max(abs(initial['camera'][0]-east), abs(initial['camera'][1]-north)) < .3 and initial['grounded'] else 2.5
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w, 0)
p.character_movement.stop_movement_immediately()
p.set_actor_enable_collision(False)
p.character_movement.set_movement_mode(unreal.MovementMode.MOVE_FLYING)
assert p.set_actor_location(unreal.Vector({east*100.}, {-north*100.}, {(eye_z-.694)*100.}), False, True)
''')
    time.sleep(2.)


def snapshot(editor, target, view, wave_override=-1.):
    _, east, north, heading, pitch = view
    editor.python(f'''
import unreal, json
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
camera = unreal.GameplayStatics.get_player_camera_manager(w, 0)
pos, rotation = camera.get_camera_location(), camera.get_camera_rotation()
player = unreal.GameplayStatics.get_player_character(w, 0).get_actor_location()
pose = [pos.x/100., -pos.y/100., pos.z/100., (rotation.yaw+90.)%360., rotation.pitch, camera.get_fov_angle()]
anchor = [player.x/100., -player.y/100., player.z/100.]
assert abs(anchor[0]-{east}) < .01 and abs(anchor[1]-{north}) < .01, anchor
assert abs(pose[0]-{east}) < .2 and abs(pose[1]-{north}) < .2, pose
assert abs((pose[3]-{heading}+180.)%360.-180.) < .01 and abs(pose[4]-{pitch}) < .01, pose
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.Water.OverrideWavesTime')-{wave_override}) < .001
actor, = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.WaterBodyOcean)
          if a.get_actor_label() == 'Native ocean - provisional']
waves = actor.get_editor_property('water_waves').get_editor_property('gerstner_waves')
rows = [{{k: wave.get_editor_property(k) for k in ('amplitude','steepness','wave_length')}} for wave in waves]
for row, wave in zip(rows, waves):
    direction = wave.get_editor_property('direction')
    row['direction'] = [direction.x, direction.y]
wb = actor.get_water_body_component()
sun, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.DirectionalLight)
light = sun.get_component_by_class(unreal.DirectionalLightComponent)
with open({str(target)!r}, 'x', encoding='utf-8') as stream:
    json.dump(dict(camera=pose, anchor=anchor, world_path=w.get_path_name(), world_seconds=unreal.GameplayStatics.get_time_seconds(w),
        real_seconds=unreal.GameplayStatics.get_real_time_seconds(w), waves=rows, material=wb.get_water_material().get_path_name(),
        sun_pitch=sun.get_actor_rotation().pitch, sun_cast_shadows=light.get_editor_property('cast_shadows')), stream, indent=2)
''')
    return json.loads(target.read_text(encoding='utf-8'))


def capture(editor, world_path, destination):
    requested = time.monotonic()
    reply, _ = editor.request('tools/call', {'name': 'call_tool', 'arguments': {
        'toolset_name': TOOLSET, 'tool_name': 'CaptureGameViewport',
        'arguments': {'world': {'refPath': world_path}, 'maxResolution': 1920},
    }})
    completed = time.monotonic()
    screenshot, = [block for block in reply['content'] if block.get('type') == 'image']
    local = base64.b64decode(screenshot['data'])
    if local[:8] != b'\x89PNG\r\n\x1a\n':
        raise RuntimeError('Viewport readback did not return a PNG')
    width, height = struct.unpack('>II', local[16:24])
    with destination.open('xb') as stream:
        stream.write(local)
    data = reply.get('structuredContent', {}).get('returnValue')
    for block in reply['content']:
        if data is None and block.get('type') == 'text':
            candidate = json.loads(block['text'])
            data = candidate.get('returnValue', candidate)
    metadata = (data or {}).get('metadata', {})
    if not {'worldTimeSeconds', 'requestFrameNumber'} <= set(metadata):
        raise RuntimeError(f'Viewport readback is missing engine timing metadata: {list(metadata)}')
    return dict(dimensions_px=[width, height], world_seconds=metadata['worldTimeSeconds'],
                request_frame=metadata['requestFrameNumber'],
                monotonic_request_s=requested, monotonic_response_s=completed, image=destination.name)


def sampled_clip(direct, frames):
    pieces = []
    for now, after in zip(frames, frames[1:]):
        pieces += [f"file '{now['image']}'", f"duration {after['world_seconds']-now['world_seconds']:.6f}"]
    pieces.append(f"file '{frames[-1]['image']}'")
    plan = direct / 'timestamps.ffconcat'
    plan.write_text('\n'.join(pieces) + '\n', encoding='ascii')
    video = direct / 'sampled-motion.mp4'
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-n', '-f', 'concat', '-i', str(plan),
                    '-vf', 'fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2', '-c:v', 'libx264', '-crf', '17',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video)], check=True)
    return digest(video)


def record(editor, output, name, seconds, sample_frequency):
    view = VIEWS[name]
    before = snapshot(editor, output / f'{name}-before.json', view)
    direct = output / name
    direct.mkdir()
    frames = []
    started = time.monotonic()
    while time.monotonic() - started < seconds or len(frames) < 2:
        beginning = time.monotonic()
        frames.append(capture(editor, before['world_path'], direct / f'{len(frames):04d}.png'))
        time.sleep(max(0., 1./sample_frequency - (time.monotonic() - beginning)))
    after = snapshot(editor, output / f'{name}-after.json', view)
    steps = [b['world_seconds']-a['world_seconds'] for a,b in zip(frames, frames[1:])]
    if (min(steps) <= 0. or max(steps) > 1. or sum(steps) < seconds*.85
            or max(abs(a-b) for a,b in zip(before['camera'],after['camera'])) > .001 or before['waves'] != after['waves']):
        raise RuntimeError(f'Capture timing or fixed-pose guard failed at {name}')
    write_json(output / f'{name}.json', dict(before=before, after=after, camera_setup=view, frames=frames,
        sampled_seconds=sum(steps), max_frame_gap_s=max(steps), frame_count=len(frames),
        timing='Game-thread world time reported during readback, with host bracket. GPU presentation and water clock may differ.'))
    print(f'{name}, {len(frames)} source frames, {sum(steps):.2f} s, maximum gap {max(steps):.3f} s', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--seconds', type=float, default=35.)
    parser.add_argument('--samples-per-second', type=float, default=8.)
    parser.add_argument('--view', action='append', choices=VIEWS)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run) or not 3. <= args.seconds <= 60. or not 1. <= args.samples_per_second <= 15.:
        parser.error('Use a unique simple run label and bounded recording duration and rate')
    expected = {'day': EXPECTED_DAY, 'morning': EXPECTED_MORNING}
    if hashes(TARGET) != expected:
        raise RuntimeError('The isolated Daylight50 maps differ from the verified build')
    output = REPORTS / f'm01-waterline-motion-{args.run}'
    output.mkdir()
    editor = Editor(TARGET / 'Sanctuary.uproject', args.port)
    write_json(output / 'run.json', {'editor': editor.identity, 'maps_before': expected,
                                      'requested_seconds': args.seconds, 'samples_per_second': args.samples_per_second})
    names = tuple(dict.fromkeys(args.view or DEFAULT_VIEWS))
    for scene in ('day', 'morning'):
        views = [name for name in names if VIEWS[name][0] == scene]
        if views:
            with play(editor, scene):
                for name in views:
                    camera_and_waves(editor, output, name, VIEWS[name])
                    record(editor, output, name, args.seconds, args.samples_per_second)
    if hashes(TARGET) != expected:
        raise RuntimeError('A saved map changed during motion capture')
    video_hashes = {}
    for name in names:
        result = json.loads((output / f'{name}.json').read_text(encoding='utf-8'))
        video_hashes[name] = sampled_clip(output / name, result['frames'])
    write_json(output / 'complete.json', {'map_hashes_unchanged': True, 'views': names,
                                          'sampled_clip_sha256': video_hashes})


if __name__ == '__main__':
    main()
