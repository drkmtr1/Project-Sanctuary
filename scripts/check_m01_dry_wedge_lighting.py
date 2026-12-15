"""Isolate the dry-sand shadow wedge and compare small lighting changes in disposable PIE."""

import argparse
from contextlib import contextmanager
import csv
import json
import re
import shutil
import struct
import subprocess
import time

import numpy as np

import check_m01_dry_berm_trial as qa


PRIOR = qa.ROOT / 'reports/local/m01-coast-dry-shoulder-compare1'
PRIOR_CONTROL = qa.ROOT / 'reports/local/m01-coast-dry-shoulder-compare_shadow'
DAY = qa.ROOT / 'reports/local/m01-packaged-beach-visual-radeon-day/capture.json'
CSV_ROOT = qa.PROJECT.parent / 'Saved/Profiling/CSV'


def read_image(path):
    with path.open('rb') as stream:
        width, height = struct.unpack('>II', stream.read(24)[16:24])
    raw = subprocess.check_output(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', str(path),
                                   '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    return np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)


def luma(pixels):
    return pixels @ np.array([.2126, .7152, .0722])


def lighting_inventory(editor, path):
    editor.python(f'''
import unreal, json
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
sun_actor, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.DirectionalLight)
sky_actor, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.SkyLight)
sun = sun_actor.get_component_by_class(unreal.DirectionalLightComponent)
sky = sky_actor.get_component_by_class(unreal.SkyLightComponent)
shore_actor, = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor)
                if a.get_actor_label() == {qa.ACTOR!r}]
shore = shore_actor.static_mesh_component
assert shore.get_editor_property('static_mesh').get_name() == 'SM_SharedShoreBlendTrial'
scene_lights = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Light)
rotation = sun_actor.get_actor_rotation()
direction = sun_actor.get_actor_forward_vector()
get_float = unreal.SystemLibrary.get_console_variable_float_value
get_int = unreal.SystemLibrary.get_console_variable_int_value
data = {{'sun_label': sun_actor.get_actor_label(), 'sky_label': sky_actor.get_actor_label(),
    'light_actors': [a.get_actor_label() for a in scene_lights],
    'sun_angles_pitch_yaw_roll': [rotation.pitch, rotation.yaw, rotation.roll],
    'sun_forward_unreal': [direction.x,direction.y,direction.z],
    'sun_source_angle_deg': sun.get_editor_property('light_source_angle'),
    'sun_lux': sun.get_editor_property('intensity'),
    'sun_mobility': str(sun.get_editor_property('mobility')),
    'sun_casts_shadows': sun.get_editor_property('cast_shadows'),
    'sun_casts_dynamic_shadows': sun.get_editor_property('cast_dynamic_shadows'),
    'sun_atmosphere': sun.get_editor_property('atmosphere_sun_light'),
    'sun_contact_shadow_length': sun.get_editor_property('contact_shadow_length'),
    'sky_intensity': sky.get_editor_property('intensity'),
    'sky_real_time_capture': sky.get_editor_property('real_time_capture'),
    'sky_source': str(sky.get_editor_property('source_type')),
    'shore_casts_shadows': shore.get_editor_property('cast_shadow'),
    'vsm': get_int('r.Shadow.Virtual.Enable'),
    'vsm_normal_bias': get_float('r.Shadow.Virtual.NormalBias'),
    'smrt_ray_count_directional': get_int('r.Shadow.Virtual.SMRT.RayCountDirectional'),
    'sky_multiplier': get_float('r.SkylightIntensityMultiplier')}}
assert data['sun_casts_shadows'] and data['sun_casts_dynamic_shadows'] and data['shore_casts_shadows']
assert data['sun_atmosphere'] and data['vsm'] == 1
unreal._wedge_lights = sun_actor, sun, sky, shore, rotation, data
with open({str(path)!r}, 'x', encoding='utf-8') as stream:
    json.dump(data,stream,indent=2)
''')
    return json.loads(path.read_text(encoding='utf-8'))


def light_state(editor, mode):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
sun_actor, sun, sky, shore, original_rotation, baseline = unreal._wedge_lights
mode = {mode!r}
sun.set_cast_shadows(mode != 'sun_caster_off')
shore.set_cast_shadow(mode != 'shore_caster_off')
sun.set_light_source_angle(baseline['sun_source_angle_deg'] + (.15 if mode == 'sun_soft015' else 0.))
unreal.SystemLibrary.execute_console_command(w,'r.SkylightIntensityMultiplier ' + str(baseline['sky_multiplier'] * (1.2 if mode == 'sky20' else 1.)))
assert sun.get_editor_property('cast_shadows') == (mode != 'sun_caster_off')
assert shore.get_editor_property('cast_shadow') == (mode != 'shore_caster_off')
''')


@contextmanager
def stationary_sun_pitch(editor, extra_elevation):
    editor.python(f'''
import unreal
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
sun, = [actor for actor in actors if isinstance(actor,unreal.DirectionalLight)]
start = sun.get_actor_rotation()
unreal._wedge_editor_sun = sun,start
assert sun.set_actor_rotation(unreal.Rotator(pitch=start.pitch-{extra_elevation},yaw=start.yaw,roll=start.roll),False)
assert abs(sun.get_actor_rotation().pitch - (start.pitch-{extra_elevation})) < .001
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
actor, start = unreal._wedge_editor_sun
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
assert actor.set_actor_rotation(start,False)
assert abs(actor.get_actor_rotation().pitch - start.pitch) < .001
del unreal._wedge_editor_sun
''')


@contextmanager
def play_in_editor(editor):
    editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
    time.sleep(7)
    try:
        yield
    finally:
        editor.python('''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
if hasattr(unreal, '_wedge_lights'):
    actor,sun,sky,shore,rotation,baseline = unreal._wedge_lights
    sun.set_cast_shadows(baseline['sun_casts_shadows'])
    sun.set_light_source_angle(baseline['sun_source_angle_deg'])
    shore.set_cast_shadow(baseline['shore_casts_shadows'])
    unreal.SystemLibrary.execute_console_command(w,'r.SkylightIntensityMultiplier '+str(baseline['sky_multiplier']))
    del unreal._wedge_lights
unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1')
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
''')
        time.sleep(2.)


def sun_visibility(editor, ordered_views, data, output):
    view = dict(ordered_views['dry-wedge'])
    lit = luma(read_image(PRIOR_CONTROL / 'lit-shoulder-03.png'))
    unshadowed = luma(read_image(PRIOR_CONTROL / 'no-dynamic-shadows-shoulder-03.png'))
    view['dimensions_px'] = [lit.shape[1], lit.shape[0]]
    ys, xs = np.mgrid[230:310, 548:622]
    dark = (lit[ys, xs] < 95.) & (unshadowed[ys, xs] - lit[ys, xs] > 24.)
    bright = (lit[ys, xs] > 125.) & (abs(unshadowed[ys, xs] - lit[ys, xs]) < 4.)
    rays = []
    for tag, mask in (('dynamic_dark', dark), ('nearby_lit', bright)):
        pixels = np.column_stack((xs[mask], ys[mask]))
        if len(pixels) < 100:
            raise RuntimeError('Too few useful darkest and near-control pixels')
        for pixel in pixels[np.linspace(6, len(pixels) - 7, 16, dtype=int)]:
            e, direction = qa.sightlines.pixel_ray(view, pixel)
            conv = [100., -100., 100.]
            rays.append((tag, pixel.tolist(), (e * conv).tolist(), ((e + 60. * direction) * conv).tolist()))
    sun_direction = [-value for value in data['sun_forward_unreal']]
    path = output / 'sun-caster-rays.json'
    editor.python(f'''
import unreal, json
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
sun = unreal.Vector(*{sun_direction!r})
def hit(start,end):
    result = unreal.SystemLibrary.line_trace_single(w,start,end,unreal.TraceTypeQuery.ECC_VISIBILITY, True, [],unreal.DrawDebugTrace.NONE,True)
    return result.to_dict() if result and result.to_dict()['blocking_hit'] else None
rows = []
for tag, pixel, start, end in {rays!r}:
    target = hit(unreal.Vector(*start),unreal.Vector(*end))
    if not target:
        continue
    p = target['location']
    n = target['impact_normal']
    offset = p + n*2. + sun*3.
    blocked = hit(offset,offset+sun*3500.)
    actor = target['hit_actor']
    record = {{'class': tag,'pixel': pixel,'receiver': actor.get_actor_label() if actor else None,
              'receiver_xyzm': [p.x/100.,-p.y/100.,p.z/100.], 'normal_dot_sun': unreal.MathLibrary.dot_vector_vector(n,sun)}}
    if blocked:
        q = blocked['location']
        a = blocked['hit_actor']
        record['blocker'] = a.get_actor_label() if a else None
        record['blocker_xyzm'] = [q.x/100.,-q.y/100.,q.z/100.]
        record['blocker_distance_m'] = blocked['distance']/100.
    rows.append(record)
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(rows,stream,indent=2)
''')


def numerical_sun_sweep(output):
    rays = json.loads((output / 'sun-caster-rays.json').read_text(encoding='utf-8'))
    installed = json.loads((output / 'lighting.json').read_text(encoding='utf-8'))
    points, faces = qa.trial.terrain.coast.read_mesh(qa.trial.route.RECEIVERS[qa.trial.ASSET])
    triangles = points[faces]
    locations = np.asarray([row['receiver_xyzm'] for row in rays])
    local = ((triangles[:, :, :2].max(axis=1) >= locations[:, :2].min(axis=0) - 22.) &
             (triangles[:, :, :2].min(axis=1) <= locations[:, :2].max(axis=0) + 22.)).all(axis=1)
    triangles = triangles[local]
    sx, sy, _ = installed['sun_forward_unreal']
    horizontal = np.array([-sx, sy, 0.])
    horizontal /= np.linalg.norm(horizontal)
    baseline = -installed['sun_angles_pitch_yaw_roll'][0]
    table = []
    for elevation in (baseline, baseline + 2., baseline + 3., baseline + 5.):
        angle = np.radians(elevation)
        direction = np.cos(angle) * horizontal + [0., 0., np.sin(angle)]
        counts = {'dynamic_dark': 0, 'nearby_lit': 0}
        for row, point in zip(rays, locations):
            hits = qa.sightlines.hits(triangles, point + .036 * direction, direction)
            if any(.03 < distance < 20. for distance, _ in hits):
                counts[row['class']] += 1
        table.append({'elevation_deg': elevation, 'blocked_counts': counts})
    return {'samples_per_group': {key: sum(row['class'] == key for row in rays) for key in counts}, 'angles': table,
            'limits': 'CPU face intersections on the audited terrain, between 3 cm and 20 m after a 3.6 cm ray step. '
                      'This diagnostic does not model a finite sun disk, VSM filtering, or material normals.'}


def image_summary(output):
    regions = {'dry-wedge': {'wedge': (548, 230, 622, 310), 'sand_control': (675, 345, 820, 430),
                             'water_control': (40, 273, 113, 307)},
               'water': {'water_control': (235, 250, 355, 310), 'sand_control': (600, 465, 735, 510)},
               'park': {'sand_control': (695, 407, 835, 498)}}
    result = {}
    for path in sorted(output.glob('*.png')):
        for name, windows in regions.items():
            if not path.stem.endswith('-' + name):
                continue
            image = read_image(path)
            result[path.stem] = {'width': image.shape[1], 'height': image.shape[0]}
            for key, (x0, y0, x1, y1) in windows.items():
                sample = luma(image[y0:y1, x0:x1])
                result[path.stem][key] = {'roi_xyxy': [x0,y0,x1,y1], 'mean_luma': float(sample.mean()),
                                           'p10_luma': float(np.percentile(sample, 10)),
                                           'pixels_below_100_luma': int((sample < 100.).sum())}
    return result


def collect_csv(name, output):
    end = time.monotonic() + 55.
    source = CSV_ROOT / (name + '.csv')
    dest = output / source.name
    while time.monotonic() < end:
        try:
            with source.open(newline='', encoding='utf-8-sig') as stream:
                fields = list(csv.DictReader(stream))
            samples = [row for row in fields if re.match(r'^\d', row.get('FrameTime') or '')]
        except (FileNotFoundError, PermissionError):
            samples = []
        if len(samples) == 420 and fields[-1].get('EVENTS') == '[HasHeaderRowAtEnd]':
            shutil.copyfile(source, dest)
            break
        time.sleep(.35)
    else:
        raise RuntimeError(f'Unreal CSV did not finish the 420-frame profile: {source}')
    summary = {}
    for key in ('FrameTime', 'GPUTime', 'GPUTiming/FrameTime', 'GameThreadTime', 'RenderThreadTime'):
        values = [float(row[key]) for row in samples if row.get(key) and float(row[key]) > 0.]
        if values:
            summary[key] = {'n': len(values), 'median_ms': float(np.median(values)), 'p95_ms': float(np.percentile(values, 95))}
    if not any(key in summary for key in ('GPUTime', 'GPUTiming/FrameTime')):
        raise RuntimeError(f'Unreal CSV has no validated GPU frame counter in {dest}')
    return summary


def wait_csv(editor, name, output):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w,'CsvProfile STARTFILE={name}.csv')
unreal.SystemLibrary.execute_console_command(w,'CsvProfile FRAMES=420')
''')
    return collect_csv(name, output)


def photoviews():
    prior = json.loads((PRIOR / 'summary.json').read_text(encoding='utf-8'))
    daytime = json.loads(DAY.read_text(encoding='utf-8'))
    if not prior['passed'] or qa.digest(qa.trial.route.MAP) != prior['map_sha256'] or daytime['map_sha256'] != prior['map_sha256']:
        raise RuntimeError('The isolated map must match the saved day and dry-wedge baselines')
    return {'dry-wedge': prior['views']['shoulder-03'], 'water': daytime['views']['04-central-shallows'],
            'park': daytime['views']['03-inland-dune']}, prior['map_sha256']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8019)
    parser.add_argument('--profile', choices=('sky20', 'sun_up5', 'sun_soft015'))
    parser.add_argument('--elevation', type=float, help='Capture a small positive daylight elevation change, up to eight degrees')
    parser.add_argument('--measure-existing', action='store_true', help='Measure images and source rays in an existing run without opening Unreal')
    parser.add_argument('--reuse-profile-first', help='Reuse a verified first baseline capture from a stopped 45/50 degree profile')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+', args.run):
        parser.error('Use an unused simple run label')
    if args.elevation is not None and (not 0. < args.elevation <= 8. or args.profile):
        parser.error('Use a separate bounded daylight elevation test, with no profiler flag')
    if args.reuse_profile_first and (args.profile != 'sun_up5' or not re.fullmatch(r'[A-Za-z0-9_]+', args.reuse_profile_first)):
        parser.error('Baseline reuse requires a simple earlier label and the same 45/50 degree profile')
    views, map_sha = photoviews()
    output = qa.ROOT / f'reports/local/m01-dry-wedge-lighting-{args.run}'
    if args.measure_existing:
        report = {'images': image_summary(output)}
        if (output / 'sun-caster-rays.json').exists():
            report['numerical_sun_elevation_sweep'] = numerical_sun_sweep(output)
        with (output / 'measured-lighting.json').open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
        print(output / 'measured-lighting.json')
        return
    output.mkdir()
    editor = qa.Editor(qa.PROJECT, args.port)
    qa.required_editor_state(editor)
    summary = {'map_sha256': map_sha, 'limits': 'Fixed daytime PIE views with frozen wave phase. Only stationary editor timings, '
               'not packaged FPS, surf motion, whole-coast behavior or a calibrated light measurement.'}
    if args.elevation is not None:
        with stationary_sun_pitch(editor, args.elevation), play_in_editor(editor):
            summary['installed_lighting'] = lighting_inventory(editor, output / 'lighting.json')
            qa.capture_views(editor, output, 'sun_elevation', views)
            summary['images'] = image_summary(output)
    elif args.profile == 'sun_up5':
        results = []
        for index, mode in enumerate(('baseline', 'sun_up5', 'sun_up5', 'baseline')):
            if index == 0 and args.reuse_profile_first:
                retained = qa.ROOT / f'reports/local/m01-dry-wedge-lighting-{args.reuse_profile_first}'
                lighting = json.loads((retained / 'lighting_0.json').read_text(encoding='utf-8'))
                pose = json.loads((retained / 'profile_0_baseline-dry-wedge-pose.json').read_text(encoding='utf-8'))
                view = views['dry-wedge']
                expected = [view['E'], view['N'], view['feet'] + view['eye'], view['grid_heading_deg'], view['pitch'], view['fov']]
                if abs(lighting['sun_angles_pitch_yaw_roll'][0] + 45.) > .001 or np.max(np.abs(np.asarray(pose) - expected)) > .15:
                    raise RuntimeError('Earlier baseline camera or solar elevation differs')
                for name in ('lighting_0.json', 'profile_0_baseline-dry-wedge-pose.json', 'profile_0_baseline-dry-wedge.png'):
                    shutil.copyfile(retained / name, output / name)
                result = collect_csv(f'm01wedge_{args.reuse_profile_first}_0_baseline', output)
                results.append({'mode': mode, 'solar_elevation_deg': 45., 'measurements': result,
                                'reused_baseline': args.reuse_profile_first})
                print(results[-1], flush=True)
                continue
            with stationary_sun_pitch(editor, 5. if mode == 'sun_up5' else 0.), play_in_editor(editor):
                values = lighting_inventory(editor, output / f'lighting_{index}.json')
                qa.capture_views(editor, output, f'profile_{index}_{mode}', {'dry-wedge': views['dry-wedge']})
                time.sleep(7.)
                result = wait_csv(editor, f'm01wedge_{args.run}_{index}_{mode}', output)
                results.append({'mode': mode, 'solar_elevation_deg': -values['sun_angles_pitch_yaw_roll'][0],
                                'measurements': result})
                print(results[-1], flush=True)
        summary['profile'] = results
    else:
        with play_in_editor(editor):
            summary['installed_lighting'] = lighting_inventory(editor, output / 'lighting.json')
            if args.profile:
                view = views['dry-wedge']
                qa.place(editor, view['E'], view['N'], view['feet'], (view['grid_heading_deg'] - 90.) % 360., view['pitch'])
                results = []
                for index, mode in enumerate(('baseline', args.profile, args.profile, 'baseline')):
                    light_state(editor, mode)
                    time.sleep(7.)
                    name = f'm01wedge_{args.run}_{index}_{mode}'
                    result = wait_csv(editor, name, output)
                    results.append({'mode': mode, 'measurements': result})
                    print(mode, result, flush=True)
                summary['profile'] = results
            else:
                sun_visibility(editor, views, summary['installed_lighting'], output)
                for mode in ('baseline', 'sun_caster_off', 'shore_caster_off', 'sun_soft015', 'sky20'):
                    light_state(editor, mode)
                    time.sleep(5.)
                    use_views = views if mode in ('baseline', 'sky20') else {'dry-wedge': views['dry-wedge']}
                    qa.capture_views(editor, output, mode, use_views)
                summary['images'] = image_summary(output)
    if qa.digest(qa.trial.route.MAP) != map_sha:
        raise RuntimeError('The isolated saved map changed')
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
