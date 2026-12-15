"""Clone, back up, install and reopen the approved sand trial in a separate local project."""

import argparse
import shutil
from pathlib import Path
import time

import capture_m01_waterline_motion as motion
import check_m01_daylight_route as route
from check_m01_pale_carbonate_sand import FINE_NORMAL_STRENGTH, MATERIALS, PALE_COLOR, PALE_WEIGHT, create_materials
from stage_m01_daylight_50 import BASE_EXE, GAME, ROOT, TARGET as SOURCE, hashes, immutable_content, read_json, write_json


COPY = ROOT / '.local/FallRecoveryTrialV2Daylight50FineSand'
BACKUP = ROOT / '.local/backups/m01-pale-carbonate-sand-before'
OUTPUT = motion.REPORTS / 'm01-pale-carbonate-saved'
BASELINE = motion.REPORTS / 'm01-pale-carbonate-dry2'
MATERIAL_FILES = tuple(Path('Content/GeneratedLocal/Materials') / (name + '.uasset') for name in MATERIALS)
EXPECTED_MAPS = {'day': motion.EXPECTED_DAY, 'morning': motion.EXPECTED_MORNING}
USED_DIRECTORIES = ('Content', 'Config', 'Build', 'Binaries', 'Plugins')
PRIVATE = Path('Source/SanctuaryFallRecovery/Private')


def unchanged_except(root):
    excluded = {file.as_posix() for file in MATERIAL_FILES}
    return {path: digest for path, digest in immutable_content(root).items() if path not in excluded}


def material_hashes(root):
    return {file.as_posix(): route.qa.digest(root / file) for file in MATERIAL_FILES}


def expect_source():
    report = read_json(BASELINE / 'complete.json')
    if (hashes(SOURCE) != EXPECTED_MAPS or report['saved_maps'] != EXPECTED_MAPS
            or report['fine_normal_strength'] != FINE_NORMAL_STRENGTH
            or report['pale_weight'] != PALE_WEIGHT or report['pale_linear_color'] != list(PALE_COLOR)
            or report['collision']['pale-fine']['max_hit_difference_m'] != 0.
            or route.qa.digest(SOURCE / GAME) != BASE_EXE):
        raise RuntimeError('Expected the verified Daylight50 source and successful temporary sand trial')
    return material_hashes(SOURCE)


def stage():
    original = expect_source()
    local = (ROOT / '.local').resolve()
    if COPY.parent.resolve() != local or BACKUP.parent.resolve().parent != local:
        raise RuntimeError('Clone or backup path is outside the expected workspace')
    if any(path.exists() for path in (COPY, BACKUP, OUTPUT)):
        raise FileExistsError('Clone, backup and report require fresh destinations')
    COPY.mkdir()
    BACKUP.mkdir(parents=True)
    OUTPUT.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', COPY)
    for folder in USED_DIRECTORIES:
        shutil.copytree(SOURCE / folder, COPY / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for file in MATERIAL_FILES:
        destination = BACKUP / file
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / file, destination)
    preserved = unchanged_except(COPY)
    if (hashes(COPY) != EXPECTED_MAPS or preserved != unchanged_except(SOURCE)
            or material_hashes(COPY) != original or material_hashes(BACKUP) != original):
        raise RuntimeError('Copied maps, materials or project files differ from source')
    write_json(OUTPUT / 'clone.json', {'source': str(SOURCE), 'clone': str(COPY), 'backup': str(BACKUP),
        'materials_before': original, 'maps': EXPECTED_MAPS, 'preserved_files': preserved})


def expect_preserved():
    manifest = read_json(OUTPUT / 'clone.json')
    if (manifest['source'] != str(SOURCE) or manifest['clone'] != str(COPY)
            or manifest['backup'] != str(BACKUP) or manifest['maps'] != EXPECTED_MAPS
            or material_hashes(BACKUP) != manifest['materials_before']
            or expect_source() != manifest['materials_before'] or hashes(COPY) != EXPECTED_MAPS
            or unchanged_except(COPY) != manifest['preserved_files']
            or unchanged_except(SOURCE) != manifest['preserved_files']):
        raise RuntimeError('Source, backup or protected clone files changed')
    return manifest['materials_before']


def install(port):
    original = expect_preserved()
    if material_hashes(COPY) != original or (OUTPUT / 'install.json').exists():
        raise RuntimeError('Expected an unmodified clone before install')
    editor = motion.Editor(COPY / 'Sanctuary.uproject', port)
    create_materials(editor, 'saved', OUTPUT / 'installed-graph-before.json', install_project=COPY)
    expect_preserved()
    new = material_hashes(COPY)
    if any(new[path] == original[path] for path in new):
        raise RuntimeError('Expected both copied materials to be serialized')
    write_json(OUTPUT / 'install.json', {'editor': editor.identity, 'materials_after': new, 'maps_unchanged': EXPECTED_MAPS})


def prepare_native_qa():
    expect_preserved()
    installed = read_json(OUTPUT / 'install.json')
    if material_hashes(COPY) != installed['materials_after'] or (OUTPUT / 'native-qa-source.json').exists():
        raise RuntimeError('Expected the verified sand material install with unmodified native QA source')
    source = ROOT / 'unreal/experiments/SanctuaryFallRecovery' / PRIVATE
    target = COPY / 'Plugins/SanctuaryFallRecovery' / PRIVATE
    if not target.resolve().is_relative_to(COPY.resolve()):
        raise RuntimeError('Native QA staging path must be inside the isolated copy')
    files = ('SanctuaryFallRecoveryModule.cpp', 'SanctuaryBeachVisualAudit.cpp',
             'SanctuaryBeachVisualAudit.h', 'SanctuarySandTurnAudit.cpp')
    changed = {}
    for name in files:
        old = target / name
        upstream = source / name
        if old.exists():
            backup = BACKUP / 'native-qa' / name
            backup.parent.mkdir(exist_ok=True)
            shutil.copy2(old, backup)
        code = upstream.read_text(encoding='utf-8')
        if name == 'SanctuaryFallRecoveryModule.cpp':
            code = replace_once(code, 'DEFINE_LOG_CATEGORY_STATIC(LogSanctuaryRecoverySmoke, Log, All);',
                'bool StartSanctuarySandTurnAudit();\nvoid StopSanctuarySandTurnAudit();\n\n'
                'DEFINE_LOG_CATEGORY_STATIC(LogSanctuaryRecoverySmoke, Log, All);')
            code = replace_once(code, 'else if (!StartSanctuaryBeachVisualAudit())',
                'else if (!StartSanctuarySandTurnAudit() && !StartSanctuaryBeachVisualAudit())')
            code = replace_once(code, '        StopSanctuaryBeachVisualAudit();',
                '        StopSanctuaryBeachVisualAudit();\n        StopSanctuarySandTurnAudit();')
        if name == 'SanctuaryBeachVisualAudit.cpp':
            code = replace_once(code, '            StartedAt = FPlatformTime::Seconds();',
                '            ExpectedMap = FParse::Param(FCommandLine::Get(), TEXT("SanctuarySandVisualMorning"))\n'
                '                ? TEXT("L_BeachMorning") : TEXT("L_BeachPreview");\n'
                '            StartedAt = FPlatformTime::Seconds();')
            code = replace_once(code, 'GetMapName().EndsWith(TEXT("L_BeachPreview"))',
                'GetMapName().EndsWith(ExpectedMap)')
            code = replace_once(code, 'The packaged daytime map and camera are required.',
                'The expected packaged beach map and camera are required.')
            code = replace_once(code, '        FString Output;',
                '        FString Output;\n        FString ExpectedMap;')
        old.write_text(code, encoding='utf-8')
        changed[(Path('Plugins/SanctuaryFallRecovery') / PRIVATE / name).as_posix()] = route.qa.digest(old)
    write_json(OUTPUT / 'native-qa-source.json', changed)


def replace_once(code, before, after):
    if code.count(before) != 1:
        raise RuntimeError(f'QA source no longer contains exactly one expected line: {before}')
    return code.replace(before, after, 1)


def verify(port):
    expect_preserved()
    saved = read_json(OUTPUT / 'install.json')
    if material_hashes(COPY) != saved['materials_after']:
        raise RuntimeError('The installed copy has changed since save')
    editor = motion.Editor(COPY / 'Sanctuary.uproject', port)
    if editor.identity['processId'] == saved['editor']['processId']:
        raise RuntimeError('Reopen the isolated editor in a new process to verify the saved shader graphs')
    editor.python(f'''
import json, unreal
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
lib = unreal.MaterialEditingLibrary
seen = {{}}
for name in {MATERIALS!r}:
    loaded = assets.load_asset('/Game/GeneratedLocal/Materials/' + name)
    rows = {{}}
    for key, prop in [('color',unreal.MaterialProperty.MP_BASE_COLOR), ('normal',unreal.MaterialProperty.MP_NORMAL)]:
        unvisited = [lib.get_material_property_input_node(loaded, prop)]
        expressions = {{}}
        while unvisited:
            node = unvisited.pop()
            if node and node.get_name() not in expressions:
                expressions[node.get_name()] = node
                unvisited.extend(lib.get_inputs_for_material_expression(loaded, node))
        gate, = [node for node in expressions.values() if node.get_class().get_name() == 'MaterialExpressionCustom'
                 and 'smoothstep(96.0, 165.0, Position.z)' in node.get_editor_property('code')]
        rows[key] = gate.get_editor_property('code')
    seen[name] = rows
with open({str(OUTPUT / 'reopened-graphs.json')!r}, 'x', encoding='utf-8') as stream:
    json.dump(seen, stream, indent=2)
''')
    route.load(editor, 'day')
    # The established dry route uses the same native mesh packages and two unchanged map files.
    reference = route.REPORTS / 'm01-daylight-route-preflight' / 'reopen-traces.json'
    if read_json(reference.parent / 'reopen.json')['saved_maps'] != EXPECTED_MAPS:
        raise RuntimeError('Expected the inherited Daylight50 collision reference')
    baseline = read_json(reference)
    plan = route.probe_plan()
    for attempt in range(10):
        trace_file = OUTPUT / f'reopen-collision-{attempt:02d}.json'
        reopened = route.qa.collision_traces(editor, trace_file, plan, [])
        if all(reopened['vertical']):
            break
        time.sleep(2.)
    ground = route.compare_probes(baseline, reopened)
    expect_preserved()
    write_json(OUTPUT / 'reopen.json', {'editor': editor.identity, 'maps': EXPECTED_MAPS,
        'materials': saved['materials_after'], 'collision': ground, 'collision_evidence': str(trace_file)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install', 'verify', 'native-qa'))
    parser.add_argument('--port', type=int, default=8021)
    args = parser.parse_args()
    if args.action == 'stage':
        stage()
    elif args.action == 'native-qa':
        prepare_native_qa()
    else:
        {'install': install, 'verify': verify}[args.action](args.port)


if __name__ == '__main__':
    main()
