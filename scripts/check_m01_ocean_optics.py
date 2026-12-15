"""Compare a bounded optical attenuation change in an isolated native ocean."""

import argparse
import re
import time

import capture_m01_waterline_motion as motion
from check_m01_pale_carbonate_sand import fixed_camera
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import snapshot_zone
from fall_recovery_trial import Editor
from stage_m01_ocean_optics import REPORT, ROOT, SOURCE, TARGET, northwest


PHASE = 20.
OCEAN = '/Game/GeneratedLocal/M01VariedSwashQA/MI_ShoreWash_Varied.MI_ShoreWash_Varied'
FAR = '/Water/Materials/WaterSurface/Water_FarMesh.Water_FarMesh'
TRIAL = '/Game/GeneratedLocal/M01OceanOpticsQA'
ATTENUATION = (10., 90., 350., 8.)
COLLISION_PROBES = ((190., 0.), (216., -17.), (17.553, 112.216), (1173.23, -395.30),
                    (-425.434, 272.26), (-422.421, 272.26), (-436., 287.), (462., -139.))


def materials(editor):
    editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib=unreal.MaterialEditingLibrary
verified=[]
previous=getattr(unreal,'_northwest_optics',[])
for name,path in (('MI_Ocean',{OCEAN!r}),('MI_FarOcean',{FAR!r})):
    source=assets.load_asset(path)
    value=lib.get_material_instance_vector_parameter_value(source,'Absorption')
    assert (value.r,value.g,value.b,value.a)==(10.,150.,350.,8.)
    destination={TRIAL!r}+'/'+name
    instance=next((item for item in previous if item.get_path_name().split('.')[0]==destination),None)
    if not instance:
        assert not assets.does_asset_exist(destination)
        instance=assets.duplicate_asset(path.split('.')[0],destination)
    assert instance and instance.get_editor_property('parent')==source.get_editor_property('parent')
    assert lib.set_material_instance_vector_parameter_value(instance,'Absorption',unreal.LinearColor(*{ATTENUATION!r}))
    value=lib.get_material_instance_vector_parameter_value(instance,'Absorption')
    assert (value.r,value.g,value.b,value.a)=={ATTENUATION!r}
    verified.append(instance)
unreal._northwest_optics=verified
''')


def assign(editor, changed):
    editor.python(f'''
import unreal
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
ocean,=[a for a in actors if isinstance(a,unreal.WaterBodyOcean)]
zone,=[a for a in actors if isinstance(a,unreal.WaterZone)]
body=ocean.get_water_body_component()
mesh=zone.get_editor_property('water_mesh')
original=[unreal.load_asset(path) for path in ({OCEAN!r},{FAR!r})]
chosen=unreal._northwest_optics if {changed!r} else original
body.set_water_material(chosen[0])
mesh.set_editor_property('far_distance_material',chosen[1])
assert body.get_water_material()==chosen[0] and mesh.get_editor_property('far_distance_material')==chosen[1]
''')


def camera_plan():
    reference = northwest.west.read_json(ROOT / 'reports/local/reference-viewpoints.json')['photos'][1]
    x, y = reference['unreal_xy_cm']
    return {'lanikai': (x / 100., -y / 100., reference['unreal_camera_z_cm_assuming_1_65m_height'] / 100.,
                        reference['grid_heading_approx_deg'], -1.6, reference['estimated_horizontal_fov_deg']),
            'spawn': (190., 0., 2.57, 90., 0., 90.), 'owner': (216., -17., 2.54, 98., -14., 90.)}


def place(editor, scene, mode, plan, live=False):
    east, north, eye, heading, pitch, fov = plan
    fixed_camera(editor, dict(E=east, N=north, feet=eye - 1.654, grid_heading_deg=heading), pitch)
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
camera,=p.get_components_by_class(unreal.CameraComponent)
camera.set_field_of_view({fov})
ocean,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
mid=ocean.get_water_body_component().get_water_material_instance()
mid.set_scalar_parameter_value('M01SwashClock',3.92)
mid.set_scalar_parameter_value('M01SwashLive',{float(live)})
absorption=mid.get_vector_parameter_value('Absorption')
assert abs(absorption.g-{ATTENUATION[1] if mode == 'trial' else 150.})<.01
unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {-1. if live else PHASE}')
''')
    time.sleep(1.5)
    return scene, east, north, heading, pitch


def frame(editor, output, scene, mode, name, plan):
    view = place(editor, scene, mode, plan)
    tag = f'{scene}-{name}-{mode}'
    pose = motion.snapshot(editor, output / f'{tag}-pose.json', view, PHASE)
    fov = plan[-1]
    if abs(pose['camera'][-1] - fov) > .02:
        raise RuntimeError(f'Expected reference-view FOV for {tag}, measured {pose["camera"][-1]}')
    rendered = motion.capture(editor, pose['world_path'], output / f'{tag}.png')
    return {'pose': pose, 'frame': rendered}


def live_checks(editor, output, plan, receipt):
    samples = {}
    for scene, view in (('day', 'lanikai'), ('morning', 'owner')):
        northwest.stage.ready(lambda: northwest.stage.route.load(editor, scene))
        for mode in ('baseline', 'trial'):
            assign(editor, mode == 'trial')
            try:
                with play_current(editor):
                    name = f'{scene}-{view}-{mode}'
                    motion.VIEWS[name] = place(editor, scene, mode, plan[view], live=True)
                    motion.record(editor, output, name, 6., 5.)
                    samples[name] = northwest.west.read_json(output / f'{name}.json')
            finally:
                northwest.stage.ready(lambda: assign(editor, False))
        a, b = (samples[f'{scene}-{view}-{mode}']['before'] for mode in ('baseline', 'trial'))
        if a['waves'] != b['waves'] or max(abs(x-y) for x, y in zip(a['camera'], b['camera'])) > .004:
            raise RuntimeError(f'Live pair moved its camera or changed waves in {scene}')
    if northwest.west.hashes(TARGET) != receipt['maps']:
        raise RuntimeError('A saved map changed during live rendering')
    northwest.west.write_json(output / 'complete.json', {'maps': receipt['maps'], 'views': list(samples),
                                                          'absorption': ATTENUATION})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8023)
    parser.add_argument('--run', default='paired-radeon')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    receipt = northwest.west.read_json(REPORT / 'clone.json')
    if northwest.west.hashes(SOURCE) != receipt['maps'] or northwest.west.hashes(TARGET) != receipt['maps']:
        raise RuntimeError('The isolated and verified source maps must match before rendering')
    output = REPORT / args.run
    output.mkdir()
    editor = Editor(TARGET / 'Sanctuary.uproject', args.port)
    materials(editor)
    plan = camera_plan()
    if args.live:
        live_checks(editor, output, plan, receipt)
        return
    results = {}
    for scene in ('day', 'morning'):
        northwest.stage.ready(lambda: northwest.stage.route.load(editor, scene))
        paired = {}
        for mode in ('baseline', 'trial'):
            assign(editor, mode == 'trial')
            try:
                with play_current(editor):
                    zone = snapshot_zone(editor, output / f'{scene}-{mode}-ocean.json')
                    ground = output / f'{scene}-{mode}-ground.json'
                    collision_traces(editor, ground, COLLISION_PROBES)
                    paired[mode] = {'zone': zone, 'collision': northwest.west.read_json(ground),
                                    'captures': {name: frame(editor, output, scene, mode, name, pose)
                                                 for name, pose in plan.items()}}
            finally:
                northwest.stage.ready(lambda: assign(editor, False))
        original, trial = paired['baseline'], paired['trial']
        if (original['collision'] != trial['collision']
                or any(original['zone'][key] != trial['zone'][key] for key in original['zone']
                       if key not in ('ocean_material', 'far_material', 'wave_asset'))):
            raise RuntimeError(f'Optics changed collision or water geometry in {scene}')
        for name in plan:
            a, b = (entry['captures'][name]['pose'] for entry in (original, trial))
            if a['waves'] != b['waves'] or max(abs(x-y) for x, y in zip(a['camera'], b['camera'])) > .004:
                raise RuntimeError(f'Optics pair changed waves or camera for {scene} {name}')
        results[scene] = paired
        print(scene, 'paired native frames and collision checks complete', flush=True)
    if northwest.west.hashes(TARGET) != receipt['maps']:
        raise RuntimeError('The disposable map files changed during the optical trial')
    northwest.west.write_json(output / 'complete.json', {'maps': receipt['maps'], 'absorption': ATTENUATION,
                                                          'camera_plan': plan, 'results': results})


if __name__ == '__main__':
    main()
