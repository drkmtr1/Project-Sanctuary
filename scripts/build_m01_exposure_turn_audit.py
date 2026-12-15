"""Relink only the morning-capable QA object using the verified FineSand UBT responses."""

from pathlib import Path
import argparse
import os
import re
import shutil
import subprocess

from check_m01_dry_berm_trial import digest
from stage_m01_daylight_50 import read_json, write_json
from stage_m01_fine_sand_exposure import GAME, OUTPUT, SOURCE, TARGET, expect_clone, verify_source
from stage_m01_pale_carbonate_sand import OUTPUT as SAND


ENGINE = Path('C:/UE59Sanctuary/Engine')
TOOLCHAIN = Path('C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.50.35717/bin/Hostx64/x64')
WINDOWS_SDK = Path('C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64')
DRIVER = Path('Plugins/SanctuaryFallRecovery/Source/SanctuaryFallRecovery/Private/SanctuarySandTurnAudit.cpp')
DEVELOPMENT = Path('Intermediate/Build/Win64/x64/Sanctuary/Development')
MODULE = 'Module.SanctuaryFallRecovery.cpp'


def quote(path):
    return '"' + path.as_posix() + '"'


def replace_once(text, previous, current):
    if text.count(previous) != 1:
        raise RuntimeError(f'Expected exactly one known response input or source line: {previous}')
    return text.replace(previous, current, 1)


def execute(program, response, log):
    environment = os.environ.copy()
    environment['PATH'] = os.pathsep.join((str(WINDOWS_SDK), str(TOOLCHAIN), environment['PATH']))
    with log.open('x', encoding='utf-8') as stream:
        result = subprocess.run([str(TOOLCHAIN/program), '@'+str(response)],
                                cwd=ENGINE/'Source', env=environment, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'{program} failed with exit {result.returncode}. Inspect {log}.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', default='qa')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a simple fresh build label')
    if not (WINDOWS_SDK/'mt.exe').is_file():
        raise RuntimeError('The Windows SDK recorded by the successful FineSand build is unavailable')
    expect_clone()
    installed = read_json(OUTPUT/'install.json')
    if set(installed['maps_after']) != {'day', 'morning'}:
        raise RuntimeError('Expected both isolated exposure maps to be installed')
    stock = verify_source()
    if 'Result: Succeeded' not in (SAND/'build.log').read_text(encoding='utf-8', errors='replace'):
        raise RuntimeError('A successful original UBT build is required to reuse its link inputs')
    inherited_driver = SOURCE/DRIVER
    candidate_driver = TARGET/DRIVER
    manifest = read_json(SAND/'native-qa-source.json')
    if (digest(inherited_driver) != manifest[DRIVER.as_posix()] or digest(candidate_driver) != digest(inherited_driver)
            or digest(TARGET/GAME) != stock['common_qa_executable_sha256']):
        raise RuntimeError('The retained native source, cloned driver or Development binary changed')
    work = TARGET/'Intermediate/ExposureTurnQA'/args.run
    if not work.resolve().is_relative_to(TARGET.resolve()) or work.exists():
        raise RuntimeError('Use a fresh compiler output directory inside the isolated copy')
    work.mkdir(parents=True)
    inherited = SOURCE/DEVELOPMENT
    unity = inherited/'SanctuaryFallRecovery'/MODULE
    compile_plan = unity.with_suffix('.cpp.obj.rsp')
    link_plan = inherited/'Sanctuary.exe.rsp'
    source_inputs = {str(path): digest(path) for path in (unity, compile_plan, link_plan, inherited_driver)}

    # Only the explicitly enabled Development test accepts the alternate map.
    driver = inherited_driver.read_text(encoding='utf-8')
    driver = replace_once(driver, '            Started = FPlatformTime::Seconds();',
        '            ExpectedMap = FParse::Param(FCommandLine::Get(), TEXT("SanctuarySandTurnMorning"))\n'
        '                ? TEXT("L_BeachMorning") : TEXT("L_BeachPreview");\n'
        '            Started = FPlatformTime::Seconds();')
    driver = replace_once(driver, 'GetMapName().EndsWith(TEXT("L_BeachPreview"))',
                          'GetMapName().EndsWith(ExpectedMap)')
    driver = replace_once(driver, 'Expected the standalone daytime map, camera and pawn.',
                          'Expected the standalone beach map, camera and pawn.')
    driver = replace_once(driver, '        FString Output;',
                          '        FString Output;\n        FString ExpectedMap;')
    trial_driver = work/DRIVER.name
    trial_driver.write_text(driver, encoding='utf-8')

    source = work/MODULE
    source.write_text(replace_once(unity.read_text(encoding='utf-8'), quote(inherited_driver), quote(trial_driver)),
                      encoding='utf-8')
    old_object = unity.with_suffix('.cpp.obj')
    new_object = work/old_object.name
    plan = compile_plan.read_text(encoding='utf-8')
    plan = replace_once(plan, quote(unity), quote(source))
    plan = replace_once(plan, '/Fo'+quote(old_object), '/Fo'+quote(new_object))
    for flag, suffix in (('/experimental:log ', '.cpp.sarif'), ('/sourceDependencies ', '.cpp.dep.json')):
        plan = replace_once(plan, flag+quote(unity.with_suffix(suffix)), flag+quote(source.with_suffix(suffix)))
    compile_response = work/'exposure-compile.rsp'
    compile_response.write_text(plan, encoding='utf-8')
    execute('cl.exe', compile_response, OUTPUT/f'{args.run}-compile.log')
    if not new_object.is_file():
        raise RuntimeError('The changed QA source did not emit the expected object')

    name = Path(GAME).name
    executable = work/name
    symbols = executable.with_suffix('.pdb')
    link = link_plan.read_text(encoding='utf-8')
    link = replace_once(link, quote(old_object), quote(new_object))
    link = replace_once(link, '/OUT:'+quote(SOURCE/GAME), '/OUT:'+quote(executable))
    link = replace_once(link, '/PDB:'+quote((SOURCE/GAME).with_suffix('.pdb')), '/PDB:'+quote(symbols))
    link_response = work/'exposure-link.rsp'
    link_response.write_text(link, encoding='utf-8')
    execute('link.exe', link_response, OUTPUT/f'{args.run}-link.log')
    if digest(executable) == stock['common_qa_executable_sha256'] or not symbols.is_file():
        raise RuntimeError('The QA relink did not produce distinct test binaries')
    if any(digest(Path(path)) != expected for path,expected in source_inputs.items()):
        raise RuntimeError('A read-only inherited compiler input changed during relink')
    candidate_driver.write_text(driver, encoding='utf-8')
    shutil.copy2(executable, TARGET/GAME)
    shutil.copy2(symbols, (TARGET/GAME).with_suffix('.pdb'))
    expect_clone()
    write_json(OUTPUT/'qa-relink.json', {'binary_sha256': digest(TARGET/GAME),
        'stock_binary_sha256': stock['common_qa_executable_sha256'], 'new_object_sha256': digest(new_object),
        'finished_driver_sha256': digest(candidate_driver), 'source_inputs': source_inputs,
        'source_build_log': str(SAND/'build.log'), 'compiler': str(TOOLCHAIN/'cl.exe'),
        'compile_response': str(compile_response), 'link_response': str(link_response)})


if __name__ == '__main__':
    main()
