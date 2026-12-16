"""Isolate the mainland veil and horizon contribution in a reversible native atmosphere comparison."""

import argparse
from contextlib import contextmanager
import re
import shutil
from unittest.mock import patch

import check_m01_mainland_cover as prior
import check_m01_packaged_mainland_cover as packaged
import stage_m01_mainland_cover_candidate as saved


ROOT, SOURCE, WEST, ROUTE, READY = saved.ROOT, saved.TARGET, saved.WEST, saved.ROUTE, saved.READY
TARGET = ROOT / '.local/FallRecoveryTrialM01AtmosphereDepth'
REPORT = ROOT / 'reports/local/m01-atmosphere-depth'
optics, profiler, fixed_frame = prior.optics, prior.profiler, prior.fixed_frame
VIEWS = {
    'ridge': prior.DETAIL_CAMERA,
    'spawn': prior.VIEWS['spawn'],
    'northwest': (-389., 260., 3.00562, 325., -13., 90.),
    'mokulua': optics.camera_plan()['lanikai'],
    'central': prior.VIEWS['central'],
    'popoia': (189.865, 0., 2.783, 56.88, 0., 65.),
}
MODES = {'baseline': {}, 'without-aerial-depth': {'distance_scale': .01},
         'higher-depth-resolution': {'depth_resolution': 64.},
         'aerial-distance-075': {'distance_scale': .75},
         'trade-clouds': {'cloud_bottom_km': .8, 'cloud_thickness_km': 1.1},
         'trade-cloud-shapes': {'cloud_bottom_km': .8, 'cloud_thickness_km': 1.1,
                                'layout_km': 72., 'density': .024, 'coverage': -.04,
                                'type_weights': (1., 0., 0., 0.)}}
MODES['trade-cloud-broken'] = {**MODES['trade-cloud-shapes'], 'coverage': -.20}


def clone():
    saved.guard(True)
    packaged.verify_identity()
    source = {'content': saved.popoia.inventory(SOURCE), 'maps': WEST.hashes(SOURCE)}
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Build', 'Config', 'Content', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    REPORT.mkdir(exist_ok=True)
    WEST.write_json(REPORT / 'clone.json', {'source': str(SOURCE), 'target': str(TARGET), 'original': source})
    preserved()


def preserved():
    record = WEST.read_json(REPORT / 'clone.json')
    if (record['source'] != str(SOURCE) or record['target'] != str(TARGET)
            or any(saved.popoia.inventory(p) != record['original']['content']
                   or WEST.hashes(p) != record['original']['maps'] for p in (SOURCE, TARGET))):
        raise RuntimeError('A saved isolated map or prior candidate asset changed')


def snapshot(editor, output, pie):
    editor.python(f'''
import json,unreal
subsystem=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
w=subsystem.{'get_game_world' if pie else 'get_editor_world'}()
sky,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.SkyAtmosphere)
c,=sky.get_components_by_class(unreal.SkyAtmosphereComponent)
fog=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ExponentialHeightFog)
cloud,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.VolumetricCloud)
component,=cloud.get_components_by_class(unreal.VolumetricCloudComponent)
def values(component,names):
    result={{}}
    for name in names:
        v=component.get_editor_property(name)
        if isinstance(v,(unreal.LinearColor,unreal.Color)):
            v=[v.r,v.g,v.b,v.a]
        elif isinstance(v,unreal.Object):
            v=v.get_path_name()
        elif not isinstance(v,(str,float,int,bool)):
            v=str(v)
        result[name]=v
    return result
keys=('aerial_pespective_view_distance_scale','aerial_perspective_start_depth','bottom_radius',
    'atmosphere_height','rayleigh_scattering_scale','rayleigh_scattering','rayleigh_exponential_distribution',
    'mie_scattering_scale','mie_scattering','mie_absorption_scale','mie_absorption','mie_exponential_distribution',
    'mie_anisotropy','sky_luminance_factor','sky_and_aerial_perspective_luminance_factor','ground_albedo')
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(sky=values(c,keys),fog=[a.get_actor_label() for a in fog],
        cloud=values(component,('layer_bottom_altitude','layer_height','material', 'view_sample_count_scale')),
        lut_depth=unreal.SystemLibrary.get_console_variable_float_value('r.SkyAtmosphere.AerialPerspectiveLUT.Depth'),
        lut_depth_resolution=unreal.SystemLibrary.get_console_variable_float_value('r.SkyAtmosphere.AerialPerspectiveLUT.DepthResolution')),stream,indent=2)
''')
    return WEST.read_json(output)


@contextmanager
def control(editor, setting):
    editor.python(f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
sky,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.SkyAtmosphere)
c,=sky.get_components_by_class(unreal.SkyAtmosphereComponent)
cloud,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.VolumetricCloud)
cloud_base,=cloud.get_components_by_class(unreal.VolumetricCloudComponent)
stock=cloud_base.get_editor_property('material')
cvar='r.SkyAtmosphere.AerialPerspectiveLUT.DepthResolution'
values={setting!r}
original=c.get_editor_property('aerial_pespective_view_distance_scale')
initial_depth=unreal.SystemLibrary.get_console_variable_float_value(cvar)
bottom=cloud_base.get_editor_property('layer_bottom_altitude')
height=cloud_base.get_editor_property('layer_height')
assert abs(original-1.)<.0001 and abs(initial_depth-16.)<.001,(original,initial_depth)
assert bottom==5. and height==10.,(bottom,height)
unreal._m01_atmosphere_original=(w,c,original,cvar,initial_depth,cloud_base,bottom,height,stock)
if 'distance_scale' in values:
    c.set_aerial_pespective_view_distance_scale(values['distance_scale'])
    assert abs(c.get_editor_property('aerial_pespective_view_distance_scale')-values['distance_scale'])<.0001
if 'depth_resolution' in values:
    unreal.SystemLibrary.execute_console_command(w,cvar+' '+str(values['depth_resolution']))
    assert abs(unreal.SystemLibrary.get_console_variable_float_value(cvar)-values['depth_resolution'])<.001
if 'cloud_bottom_km' in values:
    cloud_base.set_layer_bottom_altitude(values['cloud_bottom_km'])
    cloud_base.set_layer_height(values['cloud_thickness_km'])
    assert abs(cloud_base.get_editor_property('layer_bottom_altitude')-values['cloud_bottom_km'])<.0001
    assert abs(cloud_base.get_editor_property('layer_height')-values['cloud_thickness_km'])<.0001
if 'type_weights' in values:
    lib=unreal.MaterialEditingLibrary
    assert stock.get_name()=='m_SimpleVolumetricCloud_Inst'
    for parameter,base_value in (('Layout_CloudGlobalScale',256.),('Cloud_GlobalDensity',.008),('Cloud_GlobalCoverage',-.2)):
        assert abs(lib.get_material_instance_scalar_parameter_value(stock,parameter)-base_value)<.0001
    old_types=lib.get_material_instance_vector_parameter_value(stock,'Layout_CloudTypeMask')
    assert (old_types.r,old_types.g,old_types.b,old_types.a)==(0.,0.,0.,1.)
    material=unreal.MaterialLibrary.create_dynamic_material_instance(w,stock)
    for key,value in (('Layout_CloudGlobalScale',values['layout_km']),('Cloud_GlobalDensity',values['density']),
                      ('Cloud_GlobalCoverage',values['coverage'])):
        material.set_scalar_parameter_value(key,value)
        assert abs(material.get_scalar_parameter_value(key)-value)<.0001
    material.set_vector_parameter_value('Layout_CloudTypeMask',unreal.LinearColor(*values['type_weights']))
    typed=material.get_vector_parameter_value('Layout_CloudTypeMask')
    assert (typed.r,typed.g,typed.b,typed.a)==values['type_weights']
    cloud_base.set_material(material)
    assert cloud_base.get_editor_property('material')==material
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
w,c,scale,cvar,depth,cloud,bottom,height,stock=unreal._m01_atmosphere_original
if c.get_editor_property('aerial_pespective_view_distance_scale')!=scale:
    c.set_aerial_pespective_view_distance_scale(scale)
if unreal.SystemLibrary.get_console_variable_float_value(cvar)!=depth:
    unreal.SystemLibrary.execute_console_command(w,cvar+' '+str(depth))
if cloud.get_editor_property('layer_bottom_altitude')!=bottom:
    cloud.set_layer_bottom_altitude(bottom)
if cloud.get_editor_property('layer_height')!=height:
    cloud.set_layer_height(height)
if cloud.get_editor_property('material')!=stock:
    cloud.set_material(stock)
del unreal._m01_atmosphere_original
''')


def frames(editor, output, scene, mode, views):
    rows = {}
    for name in views:
        view = optics.place(editor, scene, 'baseline', VIEWS[name])
        rows[name] = fixed_frame(editor, output, f'{scene}-{mode}-{name}', view, 20.)
    return rows


def diagnose(editor, output):
    READY(lambda: ROUTE.load(editor, 'day'))
    baseline = READY(lambda: snapshot(editor, output / 'day-map-atmosphere.json', False))
    results = {}
    with optics.play_current(editor):
        for mode in ('baseline', 'without-aerial-depth', 'higher-depth-resolution', 'aerial-distance-075'):
            with control(editor, MODES[mode]):
                data = snapshot(editor, output / f'day-{mode}-atmosphere.json', True)
                results[mode] = {'frames': frames(editor, output, 'day', mode, ('ridge', 'mokulua', 'spawn')),
                                 'atmosphere': data}
        for mode, row in results.items():
            for name, capture in row['frames'].items():
                prior.compare_capture(results['baseline']['frames'][name], capture, f'{mode}/{name}')
    WEST.write_json(output / 'complete.json', {'baseline': baseline, 'results': results})


def pause(editor, paused):
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.GameplayStatics.set_game_paused(w,{paused!r})
assert unreal.GameplayStatics.is_game_paused(w)=={paused!r}
''')


def cloud_probe(editor, output, settings):
    evidence = {}
    for scene in ('day', 'morning'):
        READY(lambda: ROUTE.load(editor, scene))
        evidence[scene] = {}
        with optics.play_current(editor):
            for site in ('ridge', 'mokulua', 'popoia'):
                view = optics.place(editor, scene, 'baseline', VIEWS[site])
                frames = {}
                pause(editor, True)
                try:
                    for mode in ('baseline', settings, 'baseline-restored'):
                        with control(editor, MODES['baseline' if mode == 'baseline-restored' else mode]):
                            frames[mode] = fixed_frame(editor, output, f'{scene}-{mode}-{site}', view, 20.)
                finally:
                    pause(editor, False)
                original = frames['baseline']
                for mode, frame in frames.items():
                    prior.compare_capture(original, frame, f'{scene}/{site}/{mode}')
                    if frame['pose']['world_seconds'] != original['pose']['world_seconds']:
                        raise RuntimeError('The world advanced during the matched cloud render')
                evidence[scene][site] = frames
        WEST.write_json(output / f'{scene}-complete.json', evidence[scene])
    WEST.write_json(output / 'complete.json', {'frozen_camera_and_world_time': True, 'results': evidence})


def compare_cloud_invariants(baseline, candidate):
    changed = dict(candidate)
    cloud = changed.pop('cloud')
    original = dict(baseline)
    previous = original.pop('cloud')
    if (original != changed or cloud['view_sample_count_scale'] != previous['view_sample_count_scale']
            or abs(cloud['layer_bottom_altitude'] - .8) > 1.e-5
            or abs(cloud['layer_height'] - 1.1) > 1.e-5
            or not cloud['material'].startswith('/Engine/Transient.MID_m_SimpleVolumetricCloud_Inst')):
        raise RuntimeError('Expected only the ephemeral cloud control with original atmosphere and sample budgets')


def validate(editor, output, settings, run):
    results = {}
    for scene in ('day', 'morning'):
        READY(lambda: ROUTE.load(editor, scene))
        original = READY(lambda: snapshot(editor, output / f'{scene}-map-atmosphere.json', False))
        evidence = {'baseline': [], settings: []}
        queue = ('baseline', settings, settings, 'baseline') if scene == 'day' else ('baseline', settings)
        for mode in queue:
            cases = evidence[mode]
            tag = f'{scene}-{mode}-{len(cases) + 1}'
            with optics.play_current(editor):
                with control(editor, MODES[mode]):
                    sample = {'atmosphere': snapshot(editor, output / f'{tag}-atmosphere.json', True)}
                    if not cases:
                        sample['frames'] = frames(editor, output, scene, mode, VIEWS)
                        sample['water'] = optics.snapshot_zone(editor, output / f'{tag}-water.json')
                        for family, positions in (('route', ROUTE.probe_plan()), ('island', saved.popoia.trial.base.ISLAND_PROBES)):
                            target = output / f'{tag}-{family}.json'
                            optics.collision_traces(editor, target, positions)
                            sample[family] = WEST.read_json(target)
                    if scene == 'day':
                        optics.place(editor, scene, 'baseline', VIEWS['ridge'], live=True)
                        with patch.object(profiler, 'TARGET', TARGET):
                            sample['gpu'] = profiler.profile_csv(editor, output, f'M01Air-{run}-{tag}')
                cases.append(sample)
            print(f'{tag} native comparison complete', flush=True)
        a, b = evidence['baseline'][0], evidence[settings][0]
        if a['water'] != b['water'] or a['island'] != b['island'] or a['route'] != b['route']:
            raise RuntimeError(f'Water, beach route or island collision changed in {scene}')
        if settings in ('trade-cloud-broken', 'trade-cloud-shapes'):
            compare_cloud_invariants(a['atmosphere'], b['atmosphere'])
        for name in VIEWS:
            prior.compare_capture(a['frames'][name], b['frames'][name], f'{scene}/{name}')
        results[scene] = {'runs': evidence, 'saved_atmosphere': original}
        WEST.write_json(output / f'{scene}-complete.json', results[scene])
    preserved()
    WEST.write_json(output / 'complete.json', {'saved_unchanged': True, 'results': results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'diagnose', 'cloud-probe', 'validate'))
    parser.add_argument('--port', type=int, default=8031)
    parser.add_argument('--run', default='native')
    parser.add_argument('--settings', choices=('aerial-distance-075', 'higher-depth-resolution', 'trade-clouds',
                                               'trade-cloud-shapes', 'trade-cloud-broken'), default='trade-cloud-broken')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    if args.action == 'clone':
        clone()
        return
    preserved()
    output = REPORT / args.run
    output.mkdir()
    editor = optics.Editor(TARGET / 'Sanctuary.uproject', args.port)
    if args.action == 'diagnose':
        diagnose(editor, output)
    elif args.action == 'cloud-probe':
        cloud_probe(editor, output, args.settings)
    else:
        validate(editor, output, args.settings, args.run)
    preserved()


if __name__ == '__main__':
    main()
