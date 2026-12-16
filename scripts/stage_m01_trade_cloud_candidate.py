"""Save and independently reopen the audited shallow broken-cloud treatment."""

import argparse
import shutil
from pathlib import Path

import check_m01_atmosphere_depth as trial
import check_m01_packaged_mainland_cover as previous
import stage_m01_mainland_cover_candidate as mainland


ROOT, SOURCE = mainland.ROOT, mainland.TARGET
NAME = 'FallRecoveryTrialM01TradeClouds'
TARGET = ROOT / '.local' / NAME
BACKUP = ROOT / '.local/backups/m01-trade-clouds-before'
REPORT = ROOT / 'reports/local/m01-trade-clouds-saved'
REOPENED = mainland.REPORT / 'reopened'
PACKAGE_VIEWS = mainland.REPORT / 'views-pose-checked/comparison.json'
ASSET = Path('Content/GeneratedLocal/M01TradeClouds/MI_TradeClouds.uasset')
FOLDER = '/Game/GeneratedLocal/M01TradeClouds'
MATERIAL = FOLDER + '/MI_TradeClouds.MI_TradeClouds'
STOCK = '/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst'
TREATMENT = trial.MODES['trade-cloud-broken']
SCENES = mainland.SCENES
WEST, ROUTE, READY, digest = mainland.WEST, mainland.ROUTE, mainland.READY, mainland.digest
optics = trial.optics


def original_identity():
    mainland.guard(True)
    previous.verify_identity()
    reopened = WEST.read_json(mainland.REPORT / 'reopen.json')
    if (WEST.hashes(SOURCE) != reopened['maps']
            or any(digest(SOURCE / name) != value for name, value in reopened['assets'].items())):
        raise RuntimeError('The verified MainlandCoverSoft source assets differ')
    prior_shipping = ROOT / '.local/MainlandCoverShipping-candidate'
    return {'maps': reopened['maps'], 'files': mainland.popoia.inventory(SOURCE),
            'exe': digest(SOURCE / mainland.popoia.DEV_GAME), 'shipping_maps': WEST.hashes(prior_shipping)}


def pilot_identity():
    checks = trial.REPORT / 'paired-trade-clouds/complete.json'
    held = trial.REPORT / 'shallow-broken-probe/complete.json'
    negative = trial.REPORT / 'isolation-ready/complete.json'
    measures = trial.REPORT / 'paired-render-measures.json'
    original = WEST.read_json(checks)
    if not original['saved_unchanged'] or not WEST.read_json(held)['frozen_camera_and_world_time']:
        raise RuntimeError('The frozen pilot and untouched source proof are required')
    for scene in SCENES:
        a, b = [original['results'][scene]['runs'][mode][0] for mode in ('baseline', 'trade-cloud-broken')]
        trial.compare_cloud_invariants(a['atmosphere'], b['atmosphere'])
        if any(a[key] != b[key] for key in ('water', 'route', 'island')):
            raise RuntimeError(f'Pilot {scene} collision or water control differs')
    return {str(path.relative_to(ROOT)): digest(path) for path in (checks, held, negative, measures)}


def clone():
    if any(path.exists() for path in (TARGET, BACKUP, REPORT)):
        raise FileExistsError('Use the untouched cloud clone, backup and report folders')
    original, pilot = original_identity(), pilot_identity()
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for directory in ('Build', 'Config', 'Content', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / directory, TARGET / directory,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for relative in ROUTE.MAPS.values():
        backup = BACKUP / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / relative, backup)
    REPORT.mkdir()
    WEST.write_json(REPORT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), backup=str(BACKUP),
                   original=original, pilot=pilot))
    guard(False)


def guard(saved):
    record = WEST.read_json(REPORT / 'clone.json')
    original = record['original']
    files = mainland.popoia.inventory(TARGET)
    if saved:
        if not files.pop(ASSET.as_posix(), None):
            raise RuntimeError('The saved cloud instance is missing')
        for scene, relative in ROUTE.MAPS.items():
            name = relative.as_posix()
            if files[name] == original['maps'][scene]:
                raise RuntimeError(f'The saved {scene} map lacks its cloud assignment')
            files[name] = original['maps'][scene]
    if (record['source'] != str(SOURCE) or record['target'] != str(TARGET) or record['backup'] != str(BACKUP)
            or WEST.hashes(BACKUP) != original['maps'] or original_identity() != original or files != original['files']
            or pilot_identity() != record['pilot'] or digest(TARGET / mainland.popoia.DEV_GAME) != original['exe']):
        raise RuntimeError('A source, backup, game binary, or protected saved file changed')
    return record


def create_material(editor):
    READY(lambda: editor.python(f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib=unreal.MaterialEditingLibrary
src=assets.load_asset({STOCK!r})
assert src and not assets.does_asset_exist({MATERIAL!r})
instance=assets.duplicate_asset({STOCK.split('.')[0]!r},{MATERIAL.split('.')[0]!r})
assert instance and instance.get_editor_property('parent')==src.get_editor_property('parent')
for key,value in (('Layout_CloudGlobalScale',{TREATMENT['layout_km']}),('Cloud_GlobalDensity',{TREATMENT['density']}),
                  ('Cloud_GlobalCoverage',{TREATMENT['coverage']})):
    assert lib.set_material_instance_scalar_parameter_value(instance,key,value)
assert lib.set_material_instance_vector_parameter_value(instance,'Layout_CloudTypeMask',
    unreal.LinearColor(*{TREATMENT['type_weights']!r}))
lib.update_material_instance(instance)
assert assets.save_loaded_asset(instance,False)
'''))


def cloud(editor, scene, output, expected, assign=False):
    path = MATERIAL if expected else STOCK
    READY(lambda: editor.python(f'''
import json,unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor() and w.get_path_name().startswith({ROUTE.LEVELS[scene]!r}+'.')
actor,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.VolumetricCloud)
c,=actor.get_components_by_class(unreal.VolumetricCloudComponent)
if {assign!r}:
    assert c.get_editor_property('material').get_path_name()=={STOCK!r}
    assert c.get_editor_property('layer_bottom_altitude')==5. and c.get_editor_property('layer_height')==10.
    c.set_editor_property('layer_bottom_altitude',{TREATMENT['cloud_bottom_km']})
    c.set_editor_property('layer_height',{TREATMENT['cloud_thickness_km']})
    c.set_editor_property('material',unreal.load_asset({MATERIAL!r}))
mat=c.get_editor_property('material')
assert mat.get_path_name()=={path!r}
lib=unreal.MaterialEditingLibrary
fields=('layer_bottom_altitude','layer_height','tracing_start_max_distance','tracing_max_distance',
        'view_sample_count_scale','shadow_view_sample_count_scale','reflection_view_sample_count_scale_value',
        'shadow_reflection_view_sample_count_scale_value','shadow_tracing_distance','stop_tracing_transmittance_threshold')
keys=('Layout_CloudGlobalScale','Cloud_GlobalDensity','Cloud_GlobalCoverage','StormClouds')
mask=lib.get_material_instance_vector_parameter_value(mat,'Layout_CloudTypeMask')
other_vector_values={{}}
for name in lib.get_vector_parameter_names(mat):
    v=lib.get_material_instance_vector_parameter_value(mat,name)
    if str(name)!='Layout_CloudTypeMask':
        other_vector_values[str(name)]=[v.r,v.g,v.b,v.a]
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(actor=actor.get_actor_label(),material=mat.get_path_name(),parent=mat.get_editor_property('parent').get_path_name(),
                   cloud={{key:c.get_editor_property(key) for key in fields}},profile=[mask.r,mask.g,mask.b,mask.a],
                   scalars={{key:lib.get_material_instance_scalar_parameter_value(mat,key) for key in keys}},
                   other_vector_parameters=other_vector_values),stream,indent=2)
if {assign!r}:
    assert levels.save_current_level()
'''))
    return WEST.read_json(output)


def audio(editor, output):
    READY(lambda: editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
actor,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.AmbientSound)
c,=actor.get_components_by_class(unreal.AudioComponent)
r=actor.get_actor_rotation()
p=actor.get_actor_location()
opts=c.get_editor_property('attenuation_overrides')
shape=opts.get_editor_property('attenuation_shape_extents')
settings=c.get_editor_property('attenuation_settings')
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(actor=actor.get_actor_label(),position=[p.x,p.y,p.z],rotation=[r.pitch,r.yaw,r.roll],
        sound=c.get_editor_property('sound').get_path_name(),settings=settings.get_path_name() if settings else None,
        component={{key:c.get_editor_property(key) for key in ('auto_activate','volume_multiplier','pitch_multiplier',
                   'override_attenuation','allow_spatialization')}},extent=[shape.x,shape.y,shape.z],
        attenuation={{key:str(opts.get_editor_property(key)) for key in ('attenuation_shape','distance_algorithm','falloff_mode',
                     'd_b_attenuation_at_max','falloff_distance','attenuate','spatialize')}}),stream,indent=2)
'''))
    return WEST.read_json(output)


def assert_cloud(original, new):
    keys = ('actor', 'parent', 'other_vector_parameters')
    read = ('layer_bottom_altitude', 'layer_height')
    if (new['material'] != MATERIAL or any(new[key] != original[key] for key in keys)
            or any(new['cloud'][key] != val for key, val in original['cloud'].items() if key not in read)
            or abs(new['cloud']['layer_bottom_altitude'] - TREATMENT['cloud_bottom_km']) > 1.e-5
            or abs(new['cloud']['layer_height'] - TREATMENT['cloud_thickness_km']) > 1.e-5
            or tuple(new['profile']) != TREATMENT['type_weights']):
        raise RuntimeError('Native cloud settings differ outside the chosen layer and stock material profile')
    scalars = {'Layout_CloudGlobalScale': TREATMENT['layout_km'], 'Cloud_GlobalDensity': TREATMENT['density'],
               'Cloud_GlobalCoverage': TREATMENT['coverage'], 'StormClouds': original['scalars']['StormClouds']}
    if any(abs(new['scalars'][key] - value) > 1.e-6 for key, value in scalars.items()):
        raise RuntimeError('Cloud material parameters do not match the reviewed shallow profile')


def install(port):
    guard(False)
    editor = optics.Editor(TARGET / 'Sanctuary.uproject', port)
    READY(lambda: ROUTE.load(editor, 'day'))
    create_material(editor)
    for scene in SCENES:
        if scene != 'day':
            READY(lambda: ROUTE.load(editor, scene))
        original = cloud(editor, scene, REPORT / f'{scene}-original-cloud.json', False)
        audio(editor, REPORT / f'{scene}-original-surf.json')
        installed = cloud(editor, scene, REPORT / f'{scene}-saved-cloud.json', True, assign=True)
        assert_cloud(original, installed)
        print(f'{scene}: selected broken-cloud treatment saved', flush=True)
    guard(True)
    WEST.write_json(REPORT / 'install.json', dict(editor=editor.identity, maps=WEST.hashes(TARGET),
                   asset=ASSET.as_posix(), asset_sha256=digest(TARGET / ASSET), treatment=TREATMENT))


def verify(port):
    guard(True)
    installed = WEST.read_json(REPORT / 'install.json')
    editor = optics.Editor(TARGET / 'Sanctuary.uproject', port)
    if (installed['editor']['processId'] == editor.identity['processId'] or installed['maps'] != WEST.hashes(TARGET)
            or installed['asset_sha256'] != digest(TARGET / ASSET)):
        raise RuntimeError('Reopen the exact saved map and weather asset in a new editor process')
    output = REPORT / 'reopened'
    output.mkdir()
    evidence = {}
    for scene in SCENES:
        READY(lambda: ROUTE.load(editor, scene))
        for stem, actual in (
            ('scene', READY(lambda: ROUTE.snapshot(editor, scene, output / f'{scene}-scene.json'))),
            ('exposure', mainland.popoia.opens(editor, output / f'{scene}-exposure.json')),
            ('geometry', mainland.popoia.stored_geometry(editor, output / f'{scene}-geometry.json')),
        ):
            if actual != WEST.read_json(REOPENED / f'{scene}-{stem}.json'):
                raise RuntimeError(f'The saved {scene} {stem} differs from the verified source')
        new_cloud = cloud(editor, scene, output / f'{scene}-cloud.json', True)
        assert_cloud(WEST.read_json(REPORT / f'{scene}-original-cloud.json'), new_cloud)
        if new_cloud != WEST.read_json(REPORT / f'{scene}-saved-cloud.json'):
            raise RuntimeError(f'The {scene} cloud setting did not survive reopening')
        if audio(editor, output / f'{scene}-surf.json') != WEST.read_json(REPORT / f'{scene}-original-surf.json'):
            raise RuntimeError(f'The {scene} surf source, gain, or attenuation changed')
        with optics.play_current(editor):
            old_air = WEST.read_json(trial.REPORT / f'paired-trade-clouds/{scene}-baseline-1-atmosphere.json')
            new_air = trial.snapshot(editor, output / f'{scene}-air.json', True)
            if {k: v for k, v in new_air.items() if k != 'cloud'} != {k: v for k, v in old_air.items() if k != 'cloud'}:
                raise RuntimeError(f'The {scene} atmosphere outside cloud settings changed')
            if optics.snapshot_zone(editor, output / f'{scene}-water.json') != WEST.read_json(REOPENED / f'{scene}-water.json'):
                raise RuntimeError(f'The {scene} water configuration changed')
            counts = {}
            for group, points in (('route', ROUTE.probe_plan()), ('island', mainland.popoia.trial.base.ISLAND_PROBES)):
                file = output / f'{scene}-{group}-traces.json'
                optics.collision_traces(editor, file, points)
                expected, actual = [WEST.read_json(path / file.name) for path in (REOPENED, output)]
                if actual != expected:
                    raise RuntimeError(f'A {scene} {group} collision sample changed')
                counts[group] = len(actual['vertical'])
            pose, file = trial.VIEWS['mokulua'], output / f'{scene}-mokulua-ground.json'
            optics.collision_traces(editor, file, [pose[:2]])
            hit, = WEST.read_json(file)['vertical']
            if not hit or not (1. <= hit['xyz'][2] <= 15.) or hit['normal_xyz'][2] < .72:
                raise RuntimeError(f'The {scene} Mokulua photo-angle ground check failed: {hit}')
        related = WEST.read_json(mainland.REPORT / 'reopen.json')['results'][scene]['views']
        views = {**related, 'mokulua': (pose[0], pose[1], hit['xyz'][2], pose[3], pose[4])}
        evidence[scene] = dict(exact_traces=counts, exact_water=True, exact_surf=True, exact_geometry=True,
                               exact_exposure=True, exact_atmosphere_except_cloud=True, views=views)
        print(f'{scene}: exact terrain, surf, water, atmosphere and collision states verified', flush=True)
    guard(True)
    WEST.write_json(REPORT / 'reopen.json', dict(editor=editor.identity, maps=installed['maps'],
                   asset_sha256=installed['asset_sha256'], results=evidence))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'install', 'verify'))
    parser.add_argument('--port', type=int, default=8032)
    args = parser.parse_args()
    if args.action == 'clone':
        clone()
    else:
        {'install': install, 'verify': verify}[args.action](args.port)


if __name__ == '__main__':
    main()
