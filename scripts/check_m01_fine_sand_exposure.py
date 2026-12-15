"""Make bounded live-wave comparisons using a transient PIE post-process volume."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import time

import numpy as np

import capture_m01_waterline_motion as motion
import check_m01_dry_wedge_lighting as pixels
from stage_m01_daylight_50 import immutable_content
from stage_m01_pale_carbonate_sand import COPY, EXPECTED_MAPS, OUTPUT as SAVED_SAND, SOURCE, material_hashes


MODES = {'stock': {}, 'compensation': {'auto_exposure_bias': 1.20},
         'histogram': {'auto_exposure_high_percent': 80.}}
SITE_E = 127.9
SITE_N = 40.857
START_WORLD_S = 16.
END_S = 13.
RATE = 6.
REGIONS = {
    'dry_sand': (.25, .70, .65, .91),
    'water': (.70, .34, .92, .44),
    'shoreline': (.68, .44, .98, .57),
    'sky': (.52, .03, .97, .25),
}
WINDOWS = {
    'inland_initial': (.3, .95),
    'seaward_first': (3.05, 3.7),
    'seaward_settled': (5.6, 6.85),
    'inland_returned': (11.4, 12.8),
}


def configure(editor, mode, path):
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w, 0)
pc = unreal.GameplayStatics.get_player_controller(w, 0)
camera = p.get_component_by_class(unreal.CameraComponent)
assert camera.get_name() == 'FirstPersonCamera'
assert abs(camera.get_editor_property('post_process_blend_weight')-1.) < .001
assert not unreal.GameplayStatics.get_all_actors_of_class(w, unreal.PostProcessVolume)
settings = camera.get_editor_property('post_process_settings')
expected = dict(auto_exposure_bias=1., auto_exposure_low_percent=10., auto_exposure_high_percent=90.,
                auto_exposure_speed_up=3., auto_exposure_speed_down=1.,
                auto_exposure_min_brightness=-10., auto_exposure_max_brightness=20.)
names = tuple(expected) + ('auto_exposure_method', 'auto_exposure_meter_mask', 'auto_exposure_bias_curve')
assert all(not settings.get_editor_property('override_'+key) for key in names)
for key, value in expected.items():
    assert abs(settings.get_editor_property(key) - value) < .001, (key, value)
assert settings.get_editor_property('auto_exposure_method') == unreal.AutoExposureMethod.AEM_HISTOGRAM
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.DefaultFeature.AutoExposure.Bias') - 1.) < .001
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.ExposureOffset')) < .001
assert unreal.SystemLibrary.get_console_variable_int_value('r.EyeAdaptationQuality') == 2
assert unreal.SystemLibrary.get_console_variable_float_value('r.Water.OverrideWavesTime') < 0
changed = {MODES[mode]!r}
if changed:
    # The first-person reflected camera fields did not reach this rendered view.
    # Summon registers a normal engine volume in the active PIE world only.
    unreal.SystemLibrary.execute_console_command(w, 'Summon /Script/Engine.PostProcessVolume', pc)
    volume, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.PostProcessVolume)
    volume.set_editor_property('unbound', True)
    volume.set_editor_property('enabled', True)
    volume.set_editor_property('blend_weight', 1.)
    trial = volume.get_editor_property('settings')
    for key, value in changed.items():
        trial.set_editor_property(key, value)
        trial.set_editor_property('override_'+key, True)
    volume.set_editor_property('settings', trial)
    applied = volume.get_editor_property('settings')
    for key in names:
        assert bool(applied.get_editor_property('override_'+key)) == (key in changed)
    for key, value in changed.items():
        assert abs(applied.get_editor_property(key)-value) < .001
move = p.character_movement
move.stop_movement_immediately()
p.set_actor_enable_collision(True)
move.set_movement_mode(unreal.MovementMode.MOVE_WALKING)
assert p.set_actor_location(unreal.Vector({SITE_E*100.}, {-SITE_N*100.}, 311.9), False, True)
pc.set_control_rotation(unreal.Rotator(pitch=-43., yaw=87., roll=0.))
sun, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.DirectionalLight)
light = sun.get_component_by_class(unreal.DirectionalLightComponent)
r = sun.get_actor_rotation()
values = dict(pitch=r.pitch, yaw=r.yaw, roll=r.roll, shadows=light.get_editor_property('cast_shadows'),
              intensity=light.get_editor_property('intensity'), source_angle=light.get_editor_property('light_source_angle'))
with open({str(path)!r}, 'x', encoding='utf-8') as stream:
    json.dump(dict(settings=expected, overrides=changed, overrides_via_pie_volume=bool(changed), sun=values,
                   world_seconds=unreal.GameplayStatics.get_time_seconds(w)), stream, indent=2)
''')
    return json.loads(path.read_text(encoding='utf-8'))


def begin_turn(editor):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc = unreal.GameplayStatics.get_player_controller(w, 0)
p = unreal.GameplayStatics.get_player_character(w, 0)
m = p.character_movement
camera = unreal.GameplayStatics.get_player_camera_manager(w, 0)
assert m.is_moving_on_ground()
assert unreal.GameplayStatics.get_time_seconds(w) < {START_WORLD_S} - .1
unreal._fine_sand_exposure_turn = {{'frames': [], 'last_sample': -100.}}
def tick(_):
    game = unreal.GameplayStatics.get_time_seconds(w)
    elapsed = game - {START_WORLD_S}
    if elapsed > {END_S}+1.:
        return
    outward = max(0., min(1., (elapsed-1.)/1.75))
    back = max(0., min(1., (elapsed-7.)/1.75))
    blend = outward - back
    pc.set_control_rotation(unreal.Rotator(pitch=-43.+31.*blend, yaw=87.+180.*blend, roll=0.))
    state = unreal._fine_sand_exposure_turn
    if game - state['last_sample'] >= .025:
        location, rotation = p.get_actor_location(), camera.get_camera_rotation()
        state['last_sample'] = game
        state['frames'].append([game, location.x/100., -location.y/100.,
                                (location.z-p.capsule_component.get_scaled_capsule_half_height())/100.,
                                m.is_moving_on_ground(), rotation.yaw%360., rotation.pitch])
unreal._fine_sand_exposure_turn['handle'] = unreal.register_slate_post_tick_callback(tick)
''')


def end_turn(editor, path):
    editor.python(f'''
import json, unreal
state = unreal._fine_sand_exposure_turn
unreal.unregister_slate_post_tick_callback(state['handle'])
with open({str(path)!r}, 'x', encoding='utf-8') as stream:
    json.dump(state['frames'], stream)
del unreal._fine_sand_exposure_turn
''')


def capture_turn(editor, scene, mode, output):
    output.mkdir()
    with motion.play(editor, scene):
        settings = configure(editor, mode, output / 'settings.json')
        time.sleep(3.)
        view = (scene, SITE_E, SITE_N, 177., -43.)
        first = motion.snapshot(editor, output / 'pose-before.json', view, -1.)
        begin_turn(editor)
        frames = []
        deadline = time.monotonic() + 36.
        try:
            time.sleep(max(0., START_WORLD_S - first['world_seconds'] - .25))
            while not frames or frames[-1]['world_seconds'] < START_WORLD_S + END_S:
                began = time.monotonic()
                if began > deadline:
                    raise RuntimeError('Game world time did not advance through turn')
                frames.append(motion.capture(editor, first['world_path'], output / f'{len(frames):04d}.png'))
                time.sleep(max(0., 1./RATE - (time.monotonic()-began)))
        finally:
            end_turn(editor, output / 'camera-ticks.json')
        last = motion.snapshot(editor, output / 'pose-after.json', view, -1.)
    ticks = json.loads((output / 'camera-ticks.json').read_text(encoding='utf-8'))
    points = np.asarray([row for row in ticks if row[0] >= START_WORLD_S], dtype=float)
    elapsed = np.asarray([row['world_seconds']-START_WORLD_S for row in frames])
    steps = np.diff(elapsed)
    assert min(steps) > 0. and max(steps) < .6 and elapsed[0] < .3 and elapsed[-1] >= END_S
    assert len(points) >= 65 and points[:,4].all()
    assert np.abs(points[:,1]-SITE_E).max() < .04 and np.abs(points[:,2]-SITE_N).max() < .04
    assert np.abs(points[:,3]-1.716).max() < .06
    assert first['waves'] == last['waves'] and first['sun_pitch'] == last['sun_pitch']
    assert all(frame['dimensions_px'] == frames[0]['dimensions_px'] for frame in frames)
    for frame, turn_time in zip(frames, elapsed):
        frame['turn_seconds'] = float(turn_time)
    data = dict(settings=settings, before=first, after=last, frames=frames, max_sample_gap_s=float(max(steps)),
                grounded_camera_ticks=len(points), dimensions_px=frames[0]['dimensions_px'])
    motion.write_json(output / 'turn.json', data)
    print(f'{scene} {mode}: {len(frames)} frames, max gap {max(steps):.3f}s', flush=True)
    return data


def image_stats(output, capture):
    width, height = capture['dimensions_px']
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', str(output/'%04d.png'),
               '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    crops = {}
    for key, bounds in REGIONS.items():
        left, top, right, bottom = (round(value * dim) for value, dim in zip(bounds, (width, height, width, height)))
        crops[key] = (slice(top,bottom), slice(left,right))
    rows = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        for frame in capture['frames']:
            data = process.stdout.read(width*height*3)
            if len(data) != width*height*3:
                raise RuntimeError(f'Could not decode timed sample {frame["image"]}')
            raw = np.frombuffer(data, dtype=np.uint8).reshape(height, width, 3)
            row = {'turn_seconds': frame['turn_seconds'], 'image': frame['image']}
            row['whole_frame_all_channels_ge_250_pct'] = float(100.*(raw.min(axis=2) >= 250).mean())
            for key, crop in crops.items():
                raw_crop = raw[crop]
                luma = pixels.luma(raw_crop)
                row[key] = {'mean_luma_255': float(luma.mean()),
                            'std_luma_255': float(luma.std()),
                            'all_channels_ge_250_pct': float(100.*(raw_crop.min(axis=2) >= 250).mean()),
                            'near_black_40_count': int((luma < 40.).sum())}
            rows.append(row)
        if process.stdout.read(1) or process.wait(timeout=10) != 0:
            raise RuntimeError('Unexpected decoded image count or decoder status')
    motion.write_json(output / 'image-series.json', rows)
    evidence = {}
    for window, (start, end) in WINDOWS.items():
        selected = [row for row in rows if start <= row['turn_seconds'] < end]
        if len(selected) < 3:
            raise RuntimeError(f'Too few sampled frames for {window}')
        summary = {'count': len(selected), 'whole_frame_peak_white_pct':
                   max(row['whole_frame_all_channels_ge_250_pct'] for row in selected)}
        for key in crops:
            samples = [row[key]['mean_luma_255'] for row in selected]
            summary[key] = {'median_luma_255': float(np.median(samples)),
                            'luma_span_255': float(max(samples)-min(samples)),
                            'median_spatial_std_255': float(np.median([row[key]['std_luma_255'] for row in selected])),
                            'peak_white_pct': max(row[key]['all_channels_ge_250_pct'] for row in selected),
                            'max_near_black_40_pixels': max(row[key]['near_black_40_count'] for row in selected)}
        evidence[window] = summary
    motion.write_json(output / 'windows.json', evidence)


def comparison(directories, destination):
    original, stock, trials = directories
    result = {}
    for scene in ('day', 'morning'):
        conditions = {'original': original/f'{scene}-stock', 'fine_sand': stock/f'{scene}-stock',
                      **{mode: trials/f'{scene}-{mode}' for mode in MODES if mode != 'stock'}}
        measurements = {}
        reference = json.loads((conditions['original']/'turn.json').read_text(encoding='utf-8'))
        for name, path in conditions.items():
            turn = json.loads((path/'turn.json').read_text(encoding='utf-8'))
            if (turn['dimensions_px'] != reference['dimensions_px']
                    or turn['settings']['sun'] != reference['settings']['sun']
                    or turn['before']['waves'] != reference['before']['waves']
                    or turn['before']['material'] != reference['before']['material']
                    or turn['before']['sun_cast_shadows'] != reference['before']['sun_cast_shadows']
                    or any(abs(a-b) > .002 for a,b in zip(turn['before']['camera'], reference['before']['camera']))):
                raise RuntimeError(f'Unexpected lighting, waves or viewport change in {path}')
            if name in ('compensation','histogram') and not turn['settings']['overrides_via_pie_volume']:
                raise RuntimeError('The diagnostic camera-only runs cannot be used as exposure variants')
            ticks = np.asarray(json.loads((path/'camera-ticks.json').read_text(encoding='utf-8')), dtype=float)
            for window, yaw, pitch in (('inland_initial', 87., -43.), ('seaward_settled', 267., -12.),
                                       ('inland_returned', 87., -43.)):
                start, end = (START_WORLD_S+bound for bound in WINDOWS[window])
                held = ticks[(ticks[:,0] >= start) & (ticks[:,0] < end)]
                if len(held) < 5 or np.abs(held[:,5:7]-[yaw,pitch]).max() > .05:
                    raise RuntimeError(f'Invalid held camera posture in {path}/{window}')
            windows = json.loads((path/'windows.json').read_text(encoding='utf-8'))
            near = windows['seaward_first']['water']['median_luma_255']
            stable = windows['seaward_settled']['water']['median_luma_255']
            measurements[name] = {'raw_path': str(path), 'captured_frames': len(turn['frames']),
                'max_sample_gap_s': turn['max_sample_gap_s'], 'water_first_luma': near, 'water_settled_luma': stable,
                'water_first_to_settled_luma': stable-near, 'stable': windows['seaward_settled'],
                'inland_before': windows['inland_initial'], 'inland_after': windows['inland_returned']}
        result[scene] = measurements
    motion.write_json(destination, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--original', action='store_true')
    parser.add_argument('--port', type=int, default=8021)
    parser.add_argument('--mode', choices=MODES, action='append')
    parser.add_argument('--scene', choices=('day','morning'), action='append')
    parser.add_argument('--compare', nargs=3, metavar=('ORIGINAL', 'STOCK', 'TRIALS'),
                        help='Compare already recorded project-local runs without opening Unreal')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple fresh run name')
    if args.compare:
        runs = [motion.REPORTS / f'm01-fine-sand-exposure-{tag}' for tag in args.compare]
        if any(not re.fullmatch(r'[A-Za-z0-9_-]+', tag) for tag in args.compare):
            parser.error('Use simple existing local exposure run names')
        comparison(runs, motion.REPORTS/f'm01-fine-sand-exposure-{args.run}.json')
        return
    modes = args.mode or (('stock',) if args.original else tuple(MODES))
    if args.original and any(mode != 'stock' for mode in modes):
        parser.error('The original material is used only as the stock exposure reference')
    saved = json.loads((SAVED_SAND/'reopen.json').read_text(encoding='utf-8'))
    previous = json.loads((SAVED_SAND/'clone.json').read_text(encoding='utf-8'))
    project = SOURCE if args.original else COPY
    if (motion.hashes(project) != EXPECTED_MAPS or material_hashes(COPY) != saved['materials']
            or material_hashes(SOURCE) != previous['materials_before']):
        raise RuntimeError('Expected the verified Daylight50 scene and saved FineSand materials')
    untouched = immutable_content(project)
    output = motion.REPORTS / f'm01-fine-sand-exposure-{args.run}'
    output.mkdir()
    editor = motion.Editor(project / 'Sanctuary.uproject', args.port)
    captures = {}
    try:
        for scene in (args.scene or ('day', 'morning')):
            for mode in modes:
                key = f'{scene}-{mode}'
                captures[key] = capture_turn(editor, scene, mode, output/key)
    finally:
        if immutable_content(project) != untouched or motion.hashes(project) != EXPECTED_MAPS:
            raise RuntimeError('The temporary experiment changed serialized project files')
    for key, capture in captures.items():
        image_stats(output/key, capture)
        motion.sampled_clip(output/key, capture['frames'])
    motion.write_json(output/'complete.json', {'editor': editor.identity, 'original_material': args.original,
        'saved_maps': EXPECTED_MAPS, 'serialized_content_unchanged': True,
        'captures': list(captures), 'override_settings': MODES, 'start_world_time_s': START_WORLD_S})


if __name__ == '__main__':
    main()
