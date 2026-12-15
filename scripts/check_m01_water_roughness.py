"""Compare unsaved Single Layer Water filtering on the isolated Northwest maps."""

import argparse
import re
import time
from unittest.mock import patch

import check_m01_ocean_optics as optics
import check_m01_varied_swash as profiler


ROOT = optics.ROOT
REPORT = ROOT / 'reports/local/m01-water-roughness'
TARGET = optics.TARGET
nw = optics.northwest
PHASES = (20., 22.4)
TREATMENTS = {
    'roughness': ('Water Roughness', .02, .055),
    'near-normal': ('Default Near Normal Strength', .25, .1875),
}


def configure(editor, treatment):
    parameter, baseline, changed = TREATMENTS[treatment]
    editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib=unreal.MaterialEditingLibrary
originals=[assets.load_asset(path) for path in ({optics.OCEAN!r},{optics.FAR!r})]
trials=[]
key={parameter!r}
for name,source in zip(('MI_NearOcean','MI_FarOcean'),originals):
    assert abs(lib.get_material_instance_scalar_parameter_value(source,key)-{baseline})<.00001
    destination={'/Game/GeneratedLocal/M01WaterFilteringQA/' + treatment.replace('-', '_')!r}+'/'+name
    assert not assets.does_asset_exist(destination)
    instance=assets.duplicate_asset(source.get_path_name().split('.')[0],destination)
    assert instance and instance.get_editor_property('parent')==source.get_editor_property('parent')
    assert lib.set_material_instance_scalar_parameter_value(instance,key,{changed})
    assert abs(lib.get_material_instance_scalar_parameter_value(instance,key)-{changed})<.00001
    for parameter in lib.get_scalar_parameter_names(source):
        if str(parameter)!=key:
            assert lib.get_material_instance_scalar_parameter_value(source,parameter)==lib.get_material_instance_scalar_parameter_value(instance,parameter),parameter
    trials.append(instance)
unreal._m01_roughness=(originals,trials)
''')


def assign(editor, trial):
    editor.python(f'''
import unreal
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
ocean,=[actor for actor in actors if isinstance(actor,unreal.WaterBodyOcean)]
zone,=[actor for actor in actors if isinstance(actor,unreal.WaterZone)]
body=ocean.get_water_body_component()
mesh=zone.get_editor_property('water_mesh')
expected=unreal._m01_roughness[{int(trial)}]
body.set_water_material(expected[0])
mesh.set_editor_property('far_distance_material',expected[1])
assert [body.get_water_material(),mesh.get_editor_property('far_distance_material')]==expected
''')


def verify_effective(editor, trial, parameter, value):
    editor.python(f'''
import unreal
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ocean,=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WaterBodyOcean)
zone,=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WaterZone)
mid=ocean.get_water_body_component().get_water_material_instance()
far=zone.get_editor_property('water_mesh').get_editor_property('far_distance_material')
expected=unreal._m01_roughness[{int(trial)}]
assert ocean.get_water_body_component().get_water_material()==expected[0]
assert far==expected[1]
assert abs(mid.get_scalar_parameter_value({parameter!r})-{value})<.00001
assert abs(unreal.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(far,{parameter!r})-{value})<.00001
''')


def fixed_frame(editor, output, name, view, phase):
    editor.python(f'''
import unreal
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(world,'r.Water.OverrideWavesTime {phase}')
''')
    time.sleep(1.1)
    pose = optics.motion.snapshot(editor, output / f'{name}-pose.json', view, phase)
    frame = optics.motion.capture(editor, pose['world_path'], output / f'{name}.png')
    return {'pose': pose, 'frame': frame, 'wave_override': phase}


def run_variant(editor, output, label, scene, mode, treatment, run_number, plan):
    trial = mode == 'trial'
    parameter, baseline, changed = TREATMENTS[treatment]
    value = changed if trial else baseline
    nw.stage.ready(lambda: assign(editor, trial))
    try:
        with optics.play_current(editor):
            verify_effective(editor, trial, parameter, value)
            receipt = {'parameter': parameter, 'value': value, 'fixed': {}, 'live': {}, 'gpu': {}}
            if run_number == 0:
                suffix = f'{scene}-{mode}'
                receipt['water'] = optics.snapshot_zone(editor, output / f'{suffix}-water.json')
                ground = output / f'{suffix}-ground.json'
                optics.collision_traces(editor, ground, optics.COLLISION_PROBES)
                receipt['collision'] = nw.west.read_json(ground)
                for site in ('lanikai', 'owner'):
                    view = optics.place(editor, scene, 'baseline', plan[site])
                    for index, phase in enumerate(PHASES):
                        name = f'{scene}-{site}-{mode}-phase{index + 1}'
                        receipt['fixed'][name] = fixed_frame(editor, output, name, view, phase)
                    name = f'{scene}-{site}-{mode}-live'
                    optics.motion.VIEWS[name] = optics.place(editor, scene, 'baseline', plan[site], live=True)
                    optics.motion.record(editor, output, name, 6., 5.)
                    receipt['live'][name] = nw.west.read_json(output / f'{name}.json')
            if scene == 'day':
                views = ('lanikai', 'owner') if run_number == 0 else ('owner', 'lanikai')
                for site in views:
                    optics.place(editor, scene, 'baseline', plan[site], live=True)
                    profile = f'M01Roughness-{label}-{site}-{mode}-{run_number + 1}'
                    with patch.object(profiler, 'TARGET', TARGET):
                        receipt['gpu'][site] = profiler.profile_csv(editor, output, profile)
            print(f'{scene} {mode} run {run_number + 1} complete', flush=True)
            return receipt
    finally:
        nw.stage.ready(lambda: assign(editor, False))


def same_scene(scene, a, b):
    if (a['collision'] != b['collision']
            or any(a['water'][key] != b['water'][key] for key in a['water']
                   if key not in ('ocean_material', 'far_material', 'wave_asset'))):
        raise RuntimeError(f'Water geometry or collision differs in {scene}')
    for key, pose_key in (('fixed', 'pose'), ('live', 'before')):
        for name, capture in a[key].items():
            x = capture[pose_key]
            y = b[key][name.replace('-baseline-', '-trial-')][pose_key]
            if (x['waves'] != y['waves'] or x['sun_pitch'] != y['sun_pitch']
                    or x['sun_cast_shadows'] != y['sun_cast_shadows']
                    or max(abs(i-j) for i, j in zip(x['camera'], y['camera'])) > .004):
                raise RuntimeError(f'Camera, sun, or waves changed for {name}')


def verify_disk(receipt):
    for project in (optics.SOURCE, TARGET):
        if (nw.west.hashes(project) != receipt['maps']
                or nw.stage.central.files(project) != receipt['content_and_config']):
            raise RuntimeError(f'Maps, content, or configuration changed in {project}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8025)
    parser.add_argument('--run', required=True)
    parser.add_argument('--treatment', choices=TREATMENTS, default='roughness')
    parser.add_argument('--scene', choices=('both', 'day', 'morning'), default='both')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    baseline = nw.west.read_json(optics.REPORT / 'clone.json')
    verify_disk(baseline)
    output = REPORT / args.run
    output.mkdir()
    editor = optics.Editor(TARGET / 'Sanctuary.uproject', args.port)
    configure(editor, args.treatment)
    plan = optics.camera_plan()
    results = {}
    scenes = ('day', 'morning') if args.scene == 'both' else (args.scene,)
    for scene in scenes:
        nw.stage.ready(lambda: nw.stage.route.load(editor, scene))
        modes = ('baseline', 'trial', 'trial', 'baseline') if scene == 'day' else ('baseline', 'trial')
        runs = {'baseline': [], 'trial': []}
        for mode in modes:
            group = runs[mode]
            group.append(run_variant(editor, output, args.run, scene, mode, args.treatment, len(group), plan))
        same_scene(scene, runs['baseline'][0], runs['trial'][0])
        results[scene] = runs
        nw.west.write_json(output / f'{scene}-capture-receipt.json', runs)
    verify_disk(baseline)
    nw.west.write_json(output / 'complete.json', {'maps': baseline['maps'], 'disk_verified': True,
                                                  'camera_plan': plan, 'results': results})


if __name__ == '__main__':
    main()
