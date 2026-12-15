"""Compare the existing representative cameras and collision in an unsaved daylight trial."""

import argparse
import json
import re
from pathlib import Path

import numpy as np

import check_m01_dry_berm_trial as qa
import check_m01_dry_wedge_lighting as wedge
from check_m01_packaged_beach_traverse import read_frames


LEVELS = {'day': '/Game/GeneratedLocal/Maps/L_BeachPreview', 'morning': '/Game/GeneratedLocal/Maps/L_BeachMorning'}
SOURCE = qa.PROJECT.parent
REPORTS = qa.ROOT / 'reports/local'
VISUAL_RUNS = ('m01-packaged-beach-visual-radeon-day', 'm01-packaged-beach-visual-radeon-targeted')
MAP_DIR = Path('Content/GeneratedLocal/Maps')
MAPS = {'day': MAP_DIR / 'L_BeachPreview.umap', 'morning': MAP_DIR / 'L_BeachMorning.umap'}


def load(editor, key):
    editor.python(f'''
import unreal
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor()
assert levels.load_level({LEVELS[key]!r})
''')


def snapshot(editor, key, output):
    """Read the serialized scene's light and all static-mesh collision identities."""
    editor.python(f'''
import json, unreal
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert world.get_path_name().startswith({LEVELS[key]!r} + '.')
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
def pos(v):
    return [round(v.x,6),round(v.y,6),round(v.z,6)]
def rotation(actor):
    r=actor.get_actor_rotation()
    return [round(r.pitch,6),round(r.yaw,6),round(r.roll,6)]
def properties(component, names):
    result={{}}
    for name in names:
        value=component.get_editor_property(name)
        result[name]=round(value,6) if isinstance(value,float) else value if isinstance(value,(bool,int,str)) else str(value)
    return result
terrain=[]
water=[]
sun=[]
sky=[]
for actor in actors:
    if isinstance(actor,unreal.StaticMeshActor):
        c=actor.static_mesh_component
        mesh=c.get_editor_property('static_mesh')
        body=None if mesh is None else mesh.get_editor_property('body_setup')
        terrain.append(dict(label=actor.get_actor_label(),asset=mesh.get_path_name() if mesh else None,
            position=pos(c.get_world_location()), scale=pos(c.get_world_scale()), rotation=rotation(actor),
            actor_collision=actor.get_actor_enable_collision(),collision=str(c.get_collision_enabled()),
            profile=str(c.get_collision_profile_name()), pawn=str(c.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)),
            body_policy=str(body.get_editor_property('collision_trace_flag')) if body else None,
            cast_shadow=c.get_editor_property('cast_shadow')))
    elif 'WaterBody' in actor.get_class().get_name():
        water.append(dict(label=actor.get_actor_label(),kind=actor.get_class().get_name(),
            position=pos(actor.get_actor_location()),rotation=rotation(actor),
            scale=pos(actor.get_actor_scale3d()),actor_collision=actor.get_actor_enable_collision()))
    elif isinstance(actor,unreal.DirectionalLight):
        c=actor.get_component_by_class(unreal.DirectionalLightComponent)
        sun.append(dict(label=actor.get_actor_label(),position=pos(actor.get_actor_location()),rotation=rotation(actor),
            properties=properties(c,('intensity','mobility','light_source_angle','cast_shadows',
                'cast_dynamic_shadows','atmosphere_sun_light','contact_shadow_length','indirect_lighting_intensity'))))
    elif isinstance(actor,unreal.SkyLight):
        c=actor.get_component_by_class(unreal.SkyLightComponent)
        sky.append(dict(label=actor.get_actor_label(),properties=properties(c,('intensity','mobility','real_time_capture',
                 'lower_hemisphere_is_black','cast_shadows','source_type'))))
assert len(sun)==len(sky)==1 and len(terrain)>45 and len(water)>=1
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(map={LEVELS[key]!r},sun=sun[0],sky=sky[0],meshes=sorted(terrain,key=lambda a:(a['label'],str(a['asset']),a['position'])),
        water=sorted(water,key=lambda a:a['label'])),stream,indent=2)
''')
    return json.loads(output.read_text(encoding='utf-8'))


def compare_sun_only(before, after):
    expected = json.loads(json.dumps(before))
    original = expected['sun']['rotation']
    if abs(original[0] + 45.) > .001:
        raise RuntimeError(f'Unexpected daylight baseline rotation {original}')
    expected['sun']['rotation'][0] = -50.
    if expected != after:
        raise RuntimeError('Daytime scene inventory changed beyond the five-degree sun pitch')


def known_views():
    result = {}
    daylight_sha = qa.digest(SOURCE / MAPS['day'])
    for run in VISUAL_RUNS:
        report = json.loads((REPORTS / run / 'capture.json').read_text(encoding='utf-8'))
        if report['map_sha256'] != daylight_sha:
            raise RuntimeError(f'{run} used a different saved daytime map')
        for name, view in report['views'].items():
            if qa.digest(REPORTS / run / view['image']) != view['sha256']:
                raise RuntimeError(f'The representative camera image {name} changed')
            result[name] = view
    result['12-dry-wedge'] = wedge.photoviews()[0]['dry-wedge']
    if len(result) != 12:
        raise RuntimeError('Expected all 11 packaged reference cameras and the close wedge view')
    return result


def probe_plan():
    recorded = read_frames(REPORTS / 'm01-packaged-beach-traverse-radeon/frames.csv')
    values = np.asarray(recorded)
    selected = np.unique(np.searchsorted(values[:, 0], np.linspace(0, 180., 181)))
    if not (values[selected, 5] == 1.).all() or values[selected, 6:8].any():
        raise RuntimeError('Representative walk positions need recovered-free ground evidence')
    extra = [[187., -19.], [205.2, -17.2], [209.9, -24.], [256., -56.], [311.4, -79.4]]
    return [*values[selected, 2:4].tolist(), *extra]


def compare_probes(baseline, candidate):
    before, after = [item['vertical'] for item in (baseline, candidate)]
    if len(before) != len(after) or any(a is None or b is None or a['actor'] != b['actor'] for a, b in zip(before, after)):
        raise RuntimeError('A representative collision trace lost or changed its hit actor')
    differences = np.asarray([np.asarray(a['xyz']) - b['xyz'] for a, b in zip(before, after)])
    normal_changes = np.asarray([np.asarray(a['normal_xyz']) - b['normal_xyz'] for a, b in zip(before, after)])
    if (not np.isfinite(differences).all() or not np.isfinite(normal_changes).all()
            or np.abs(differences).max() > .001 or np.abs(normal_changes).max() > 1.e-5):
        raise RuntimeError('A collision trace moved more than one millimeter or its surface normal changed')
    return {'trace_count': len(before), 'max_hit_difference_m': float(np.abs(differences).max()),
            'max_normal_component_difference': float(np.abs(normal_changes).max()),
            'hit_actors': sorted({row['actor'] for row in before})}


def compare_poses(output, views):
    maximum = 0.
    for name in views:
        baseline, candidate = [np.asarray(json.loads((output / f'{phase}-{name}-pose.json').read_text(encoding='utf-8')))
                               for phase in ('day45', 'day50')]
        difference = float(np.abs(baseline - candidate).max())
        if not np.isfinite(difference) or difference > .02:
            raise RuntimeError(f'Matched editor camera {name} moved by more than 0.02 m/degrees')
        maximum = max(maximum, difference)
    return maximum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--port', type=int, default=8019)
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+', args.run):
        parser.error('Use an unused simple label')
    views, probes = known_views(), probe_plan()
    hashes = {key: qa.digest(SOURCE / path) for key, path in MAPS.items()}
    output = REPORTS / f'm01-daylight-route-{args.run}'
    output.mkdir()
    (output / 'plan.json').write_text(json.dumps({'views': views, 'probes': probes, 'source_maps': hashes}, indent=2))
    editor = qa.Editor(qa.PROJECT, args.port)
    qa.required_editor_state(editor)
    load(editor, 'morning')
    morning = snapshot(editor, 'morning', output / 'morning-before.json')
    load(editor, 'day')
    baseline = snapshot(editor, 'day', output / 'day45.json')
    base_probes = qa.collision_traces(editor, output / 'day45-traces.json', probes, [])
    with wedge.play_in_editor(editor):
        qa.capture_views(editor, output, 'day45', views)
    with wedge.stationary_sun_pitch(editor, 5.):
        candidate = snapshot(editor, 'day', output / 'day50.json')
        compare_sun_only(baseline, candidate)
        trial_probes = qa.collision_traces(editor, output / 'day50-traces.json', probes, [])
        collision = compare_probes(base_probes, trial_probes)
        with wedge.play_in_editor(editor):
            qa.capture_views(editor, output, 'day50', views)
    if snapshot(editor, 'day', output / 'day-restored.json') != baseline:
        raise RuntimeError('The original daylight state was not restored')
    load(editor, 'morning')
    if snapshot(editor, 'morning', output / 'morning-after.json') != morning:
        raise RuntimeError('The morning scene inventory changed during the daytime trial')
    load(editor, 'day')
    if hashes != {key: qa.digest(SOURCE / path) for key, path in MAPS.items()}:
        raise RuntimeError('A saved source map changed')
    summary = {'passed_technical_guards': True, 'visual_approval_pending': True,
               'source_maps': hashes, 'representative_pairs': len(views), 'collision': collision,
               'max_pose_difference_m_or_deg': compare_poses(output, views),
               'morning_inventory_unchanged': True, 'day_inventory_except_pitch_unchanged': True,
               'limitations': 'Editor viewport review at held first-person cameras with frozen waves. '
                              'Sampled visibility/collision agreement leaves continuous movement and water motion unverified.'}
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
