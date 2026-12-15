"""Save, back up, and verify two map-scoped exposure volumes in a new FineSand copy."""

import argparse
import shutil
import time

import check_m01_daylight_route as route
from fall_recovery_trial import Editor
from stage_m01_daylight_50 import ROOT, hashes, immutable_content, read_json, write_json
from stage_m01_pale_carbonate_sand import COPY as SOURCE, EXPECTED_MAPS, OUTPUT as SAND, expect_preserved, material_hashes


PROJECT_NAME = 'FallRecoveryTrialV2Daylight50FineSandEV020'
TARGET = ROOT / '.local' / PROJECT_NAME
BACKUP = ROOT / '.local/backups/m01-fine-sand-exposure-before'
OUTPUT = route.REPORTS / 'm01-fine-sand-exposure-saved'
LEVEL_ACTOR = 'Beach exposure compensation +0.20 EV'
EXPOSURE_BIAS = 1.20
GAME = 'Binaries/Win64/Sanctuary.exe'
MAPS = route.MAPS
REFERENCE = route.REPORTS / 'm01-daylight-route-preflight'
REFERENCE_FILE = {'day': 'day50.json', 'morning': 'morning-before.json'}


def protected_content(project):
    morning = MAPS['morning'].as_posix()
    return {path: digest for path, digest in immutable_content(project).items() if path != morning}


def verify_trial():
    result = read_json(route.REPORTS / 'm01-fine-sand-exposure-comparison.json')
    for scene, conditions in result.items():
        candidate = conditions['compensation']
        stock = conditions['fine_sand']
        if (candidate['water_settled_luma'] <= stock['water_settled_luma']
                or candidate['stable']['shoreline']['max_near_black_40_pixels']
                or candidate['stable']['whole_frame_peak_white_pct'] > stock['stable']['whole_frame_peak_white_pct']+.01):
            raise RuntimeError(f'The temporary +0.20 EV guard did not pass in {scene}')
        settings = read_json(route.REPORTS / 'm01-fine-sand-exposure-candidate2' / f'{scene}-compensation/settings.json')
        if not settings['overrides_via_pie_volume'] or settings['overrides'] != {'auto_exposure_bias': EXPOSURE_BIAS}:
            raise RuntimeError(f'The approved exposure was not the only transient override in {scene}')


def verify_source():
    expect_preserved()
    package = read_json(SAND / 'package-identity.json')
    reopened = read_json(SAND / 'reopen.json')
    if (hashes(SOURCE) != EXPECTED_MAPS or material_hashes(SOURCE) != reopened['materials']
            or route.qa.digest(SOURCE / GAME) != package['common_qa_executable_sha256']):
        raise RuntimeError('Expected the verified FineSand maps, materials, and Development binary')
    return package


def stage():
    verify_trial()
    package = verify_source()
    local = (ROOT / '.local').resolve()
    if TARGET.parent.resolve() != local or BACKUP.parent.resolve().parent != local:
        raise RuntimeError('Exposure stage or backup is outside its named workspace location')
    if any(path.exists() for path in (TARGET, BACKUP, OUTPUT)):
        raise FileExistsError('A fresh exposure copy, backup, and report are required')
    TARGET.mkdir()
    OUTPUT.mkdir()
    BACKUP.mkdir(parents=True)
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Config', 'Content', 'Build', 'Binaries', 'Plugins'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for path in MAPS.values():
        destination = BACKUP / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / path, destination)
    protected = protected_content(TARGET)
    if protected != protected_content(SOURCE) or hashes(TARGET) != EXPECTED_MAPS or hashes(BACKUP) != EXPECTED_MAPS:
        raise RuntimeError('The source and clone differ before install')
    if route.qa.digest(TARGET / GAME) != package['common_qa_executable_sha256']:
        raise RuntimeError('FineSand Development executable copy does not match source')
    write_json(OUTPUT / 'clone.json', {'source': str(SOURCE), 'target': str(TARGET), 'backup': str(BACKUP),
        'source_maps': EXPECTED_MAPS, 'source_binary': package['common_qa_executable_sha256'],
        'protected_content': protected})


def expect_clone():
    manifest = read_json(OUTPUT / 'clone.json')
    verify_source()
    if (manifest['source'] != str(SOURCE) or manifest['target'] != str(TARGET) or manifest['backup'] != str(BACKUP)
            or hashes(BACKUP) != EXPECTED_MAPS or protected_content(TARGET) != manifest['protected_content']
            or protected_content(SOURCE) != manifest['protected_content']):
        raise RuntimeError('Protected source, backup, or clone assets differ from staging')
    return manifest


def volume(editor, scene, destination, save=False):
    editor.python(f'''
import json, unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve() == Path({str(TARGET)!r}).resolve()
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert not levels.is_in_play_in_editor()
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert w.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.DefaultFeature.AutoExposure.Bias') - 1.) < .001
materials = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
volumes = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.PostProcessVolume)
if {save!r}:
    assert not volumes
    actor = materials.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.,0.,0.))
    assert actor
    actor.set_actor_label({LEVEL_ACTOR!r})
    actor.set_editor_property('unbound', True)
    actor.set_editor_property('enabled', True)
    actor.set_editor_property('blend_weight', 1.)
    actor.set_editor_property('priority', 0.)
    settings = actor.get_editor_property('settings')
    settings.set_editor_property('auto_exposure_bias', {EXPOSURE_BIAS})
    settings.set_editor_property('override_auto_exposure_bias', True)
    actor.set_editor_property('settings', settings)
volumes = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.PostProcessVolume)
actor, = volumes
assert actor.get_actor_label() == {LEVEL_ACTOR!r}
assert actor.get_editor_property('enabled') and actor.get_editor_property('unbound')
assert actor.get_editor_property('blend_weight') == 1. and actor.get_editor_property('priority') == 0.
settings = actor.get_editor_property('settings')
# Compare every exposed override flag with a clean volume, not just exposure flags.
empty = unreal.PostProcessSettings()
flags = [key for key in dir(empty) if key.startswith('override_')]
assert len(flags) > 100
changed = [key for key in flags if settings.get_editor_property(key) != empty.get_editor_property(key)]
assert changed == ['override_auto_exposure_bias'], changed
bias = settings.get_editor_property('auto_exposure_bias')
assert abs(bias - {EXPOSURE_BIAS}) < .001
if {save!r}:
    assert levels.save_current_level()
row = dict(actor=actor.get_actor_label(), unbound=True, blend_weight=1., priority=0.,
           world=w.get_path_name(), override_flags=changed, exposure_bias=bias)
with open({str(destination)!r}, 'x', encoding='utf-8') as stream:
    json.dump(row, stream, indent=2)
''')
    return read_json(destination)


def install(port):
    expect_clone()
    if (OUTPUT / 'install.json').exists():
        raise RuntimeError('The exposure copy has already been installed')
    editor = Editor(TARGET / 'Sanctuary.uproject', port)
    initial = hashes(TARGET)
    for scene in ('day', 'morning'):
        ready(lambda: route.load(editor, scene))
        volume_file = OUTPUT / f'{scene}-volume-installed.json'
        if initial[scene] == EXPECTED_MAPS[scene]:
            verify_scene(editor, scene, 'before')
            ready(lambda: volume(editor, scene, volume_file, save=True))
        else:
            prior_volume = read_json(volume_file)
            if ready(lambda: volume(editor, scene, OUTPUT / f'{scene}-volume-resumed.json')) != prior_volume:
                raise RuntimeError(f'Partial install cannot be safely resumed in {scene}')
        verify_scene(editor, scene, 'after')
    saved = hashes(TARGET)
    if any(saved[scene] == EXPECTED_MAPS[scene] for scene in saved):
        raise RuntimeError('Expected a serialized exposure volume in each beach map')
    expect_clone()
    write_json(OUTPUT / 'install.json', {'editor': editor.identity, 'maps_after': saved})


def ready(action):
    for attempt in range(10):
        try:
            return action()
        except RuntimeError as error:
            if 'the Unreal Editor is running a slow task' not in str(error) or attempt == 9:
                raise
            time.sleep(2.)


def verify_scene(editor, scene, label):
    if read_json(REFERENCE / 'reopen.json')['saved_maps'] != EXPECTED_MAPS:
        raise RuntimeError('Expected the independently verified stock scene inventory')
    expected = read_json(REFERENCE / REFERENCE_FILE[scene])
    for attempt in range(10):
        destination = OUTPUT / f'{scene}-{label}-{attempt:02d}.json'
        actual = read_json(destination) if destination.exists() else ready(lambda: route.snapshot(editor, scene, destination))
        if actual == expected:
            return
        time.sleep(2.)
    raise RuntimeError(f'Existing lighting or terrain differs from the settled stock {scene} scene')


def verify(port):
    expect_clone()
    saved = read_json(OUTPUT / 'install.json')
    if hashes(TARGET) != saved['maps_after']:
        raise RuntimeError('Saved exposure maps changed since install')
    editor = Editor(TARGET / 'Sanctuary.uproject', port)
    if editor.identity['processId'] == saved['editor']['processId']:
        raise RuntimeError('Reopen the exposure copy in a fresh editor process')
    for scene in ('morning', 'day'):
        ready(lambda: route.load(editor, scene))
        reopened = ready(lambda: volume(editor, scene, OUTPUT/f'{scene}-volume-reopened.json'))
        if reopened != read_json(OUTPUT/f'{scene}-volume-installed.json'):
            raise RuntimeError(f'The {scene} volume was not serialized as tested')
        verify_scene(editor, scene, 'reopened')
    plan = route.probe_plan()
    baseline = read_json(route.REPORTS/'m01-daylight-route-preflight/reopen-traces.json')
    for attempt in range(10):
        raw = OUTPUT/f'collision-{attempt:02d}.json'
        hits = route.qa.collision_traces(editor, raw, plan, [])
        if all(hits['vertical']):
            break
        time.sleep(2.)
    collision = route.compare_probes(baseline, hits)
    expect_clone()
    if hashes(TARGET) != saved['maps_after']:
        raise RuntimeError('The original map packages changed during readback')
    write_json(OUTPUT/'reopen.json', {'editor': editor.identity, 'maps': saved['maps_after'],
                                     'collision': collision, 'collision_file': str(raw)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage','install','verify'))
    parser.add_argument('--port', type=int, default=8021)
    args = parser.parse_args()
    if args.action == 'stage':
        stage()
    else:
        {'install': install, 'verify': verify}[args.action](args.port)


if __name__ == '__main__':
    main()
