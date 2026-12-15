"""Save and verify a five-degree sunlight change in one separately named M01 copy."""

import argparse
import json
from pathlib import Path
import shutil

import check_m01_daylight_route as route
from capture_m01_packaged_beach_views import PACKAGE
from fall_recovery_trial import Editor


ROOT = route.qa.ROOT
TARGET = ROOT / '.local/FallRecoveryTrialV2Daylight50'
BACKUP = ROOT / '.local/backups/m01-daylight-50-before'
BASE_EXE = '9e44ad9510095739f5fad7cd1a6e8e25d57154d34dc27801aced70cd76ec43cd'
GAME = Path('Binaries/Win64/Sanctuary.exe')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def hashes(root):
    return {key: route.qa.digest(root / path) for key, path in route.MAPS.items()}


def immutable_content(root):
    included = [root / 'Sanctuary.uproject']
    for folder in ['Config', 'Content']:
        included.extend(sorted(file for file in (root / folder).rglob('*') if file.is_file()))
    return {file.relative_to(root).as_posix(): route.qa.digest(file) for file in included
            if file.relative_to(root) != route.MAPS['day']}


def require_source(output):
    preflight = read_json(output / 'summary.json')
    review = read_json(output / 'visual-review.json')
    views = read_json(output / 'plan.json')['views']
    if (not preflight['passed_technical_guards'] or review.get('acceptable_for_isolated_save') is not True
            or len(views) != 12 or set(review.get('views', {})) != set(views)
            or preflight['source_maps'] != hashes(route.SOURCE)):
        raise RuntimeError('The unchanged V2 source and a completed visual/technical preflight are required')
    route.compare_poses(output, views)
    return preflight['source_maps']


def stage(output):
    source_maps = require_source(output)
    local = (ROOT / '.local').resolve()
    if TARGET.parent.resolve() != local or BACKUP.parent.resolve().parent != local:
        raise RuntimeError('Isolated paths must resolve inside this workspace')
    if TARGET.exists() or BACKUP.exists():
        raise FileExistsError('A clone or its reversible backup already exists')
    if route.qa.digest(PACKAGE / GAME.name) != BASE_EXE:
        raise RuntimeError('Expected the retained native visual QA executable')
    TARGET.mkdir()
    BACKUP.mkdir(parents=True)
    for label, path in route.MAPS.items():
        backup = BACKUP / path.name
        shutil.copy2(route.SOURCE / path, backup)
        if route.qa.digest(backup) != source_maps[label]:
            raise RuntimeError(f'Backup verification failed for {path}')
    shutil.copy2(route.SOURCE / 'Sanctuary.uproject', TARGET)
    for directory in ('Config', 'Content', 'Build', 'Binaries', 'Plugins'):
        shutil.copytree(route.SOURCE / directory, TARGET / directory,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for file in ('Sanctuary.exe', 'Sanctuary.pdb'):
        shutil.copy2(PACKAGE / file, TARGET / GAME.parent / file)
    copied = immutable_content(TARGET)
    if copied != immutable_content(route.SOURCE) or source_maps != hashes(TARGET):
        raise RuntimeError('Clone content does not match the verified source')
    if route.qa.digest(TARGET / GAME) != BASE_EXE:
        raise RuntimeError('Cloned game executable differs from the retained native visual QA executable')
    write_json(output / 'clone.json', {'source': str(route.SOURCE), 'target': str(TARGET), 'backup': str(BACKUP),
                                      'source_maps': source_maps, 'preserved_files': copied, 'executable_sha256': BASE_EXE})


def expect_clone(output):
    manifest = read_json(output / 'clone.json')
    if (Path(manifest['target']) != TARGET or Path(manifest['source']) != route.SOURCE
            or Path(manifest['backup']) != BACKUP or hashes(route.SOURCE) != manifest['source_maps']
            or immutable_content(TARGET) != manifest['preserved_files']):
        raise RuntimeError('Source or isolated clone content differs from the staging manifest')
    for key, file in route.MAPS.items():
        if route.qa.digest(BACKUP / file.name) != manifest['source_maps'][key]:
            raise RuntimeError(f'Backup verification failed for {file}')
    return manifest['source_maps']


def install(output, port):
    source_maps = expect_clone(output)
    if hashes(TARGET) != source_maps or (output / 'install.json').exists():
        raise RuntimeError('The isolated copy must be an untouched clone before install')
    editor = Editor(TARGET / 'Sanctuary.uproject', port)
    route.load(editor, 'day')
    before = route.snapshot(editor, 'day', output / 'install-before.json')
    if before != read_json(output / 'day45.json'):
        raise RuntimeError('Cloned day scene differs from validated baseline')
    editor.python(f'''
import unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve() == Path({str(TARGET)!r}).resolve()
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert not levels.is_in_play_in_editor() and world.get_path_name().startswith({route.LEVELS['day']!r} + '.')
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
sun, = [actor for actor in actors if isinstance(actor,unreal.DirectionalLight)]
start = sun.get_actor_rotation()
assert abs(start.pitch+45.) < .001
with unreal.ScopedEditorTransaction('Trial daylight sun pitch 50 degrees'):
    sun.modify()
    assert sun.set_actor_rotation(unreal.Rotator(pitch=-50.,yaw=start.yaw,roll=start.roll),False)
assert abs(sun.get_actor_rotation().pitch+50.) < .001
assert levels.save_current_level()
''')
    saved = hashes(TARGET)
    if saved['day'] == source_maps['day'] or saved['morning'] != source_maps['morning']:
        raise RuntimeError('Expected only the copied daytime map bytes to change')
    expect_clone(output)
    write_json(output / 'install.json', {'saved_maps': saved, 'editor': editor.identity})


def verify(output, port):
    expect_clone(output)
    saved = read_json(output / 'install.json')
    if hashes(TARGET) != saved['saved_maps']:
        raise RuntimeError('Isolated maps changed since install')
    editor = Editor(TARGET / 'Sanctuary.uproject', port)
    if editor.identity['processId'] == saved['editor']['processId']:
        raise RuntimeError('Reopen in a new isolated editor process to verify serialization')
    route.load(editor, 'morning')
    morning = route.snapshot(editor, 'morning', output / 'reopen-morning.json')
    if morning != read_json(output / 'morning-before.json'):
        raise RuntimeError('Morning scene differs after reopening the clone')
    route.load(editor, 'day')
    day = route.snapshot(editor, 'day', output / 'reopen-day50.json')
    if day != read_json(output / 'day50.json'):
        raise RuntimeError('Reopened daylight scene differs from the validated unsaved scene')
    plan = read_json(output / 'plan.json')
    probes = route.qa.collision_traces(editor, output / 'reopen-traces.json', plan['probes'], [])
    collision = route.compare_probes(read_json(output / 'day45-traces.json'), probes)
    if hashes(TARGET) != saved['saved_maps']:
        raise RuntimeError('Map hashes changed while verifying')
    write_json(output / 'reopen.json', {'passed': True, 'editor': editor.identity, 'collision': collision,
                                        'morning_unchanged': True, 'day_unchanged_except_pitch': True,
                                        'saved_maps': saved['saved_maps']})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'install', 'verify'])
    parser.add_argument('--preflight', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8021)
    args = parser.parse_args()
    output = args.preflight.resolve(strict=True)
    if output.parent != route.REPORTS or not output.name.startswith('m01-daylight-route-'):
        parser.error('Expected the workspace-local daytime preflight output')
    if args.action == 'stage':
        stage(output)
    else:
        {'install': install, 'verify': verify}[args.action](output, args.port)


if __name__ == '__main__':
    main()
