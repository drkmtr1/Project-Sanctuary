"""Cook Trade Clouds with verified Shipping code and validate the separate local package."""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import check_m01_mainland_shipping as archive
import check_m01_northwest_shipping as shipping
import check_m01_packaged_trade_clouds as dev


ROOT, digest, west = dev.ROOT, dev.digest, dev.WEST
REPORT = ROOT / 'reports/local/m01-trade-cloud-shipping'
DONOR = ROOT / '.local/NWShoreShipping-release'
DONOR_REPORT = ROOT / 'reports/local/m01-northwest-shipping/release'
PLUGIN = Path('Plugins/SanctuaryFallRecovery')
GAME = Path('Binaries/Win64/Sanctuary-Win64-Shipping.exe')
TARGET_RECEIPT = GAME.with_suffix('.target')
MODULES = PLUGIN / 'Binaries/Win64/UnrealEditor.modules'
OBJECTS = (*archive.REQUIRED, dev.stage.ASSET.name)
TEMPLATE_INPUT = Path('Saved/Cooked/Windows/Templates/TemplateResources/High/Input/Content')


def receipt(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def inventory(root, prefix):
    return {p.relative_to(root).as_posix(): digest(p) for p in (root / prefix).rglob('*') if p.is_file()}


def native_inputs(project):
    files = {**inventory(project, 'Config'), **inventory(project, 'Build'), **inventory(project, 'Source')}
    files = {name: checksum for name, checksum in files.items() if not name.startswith('Build/Windows/FileOpenOrder/')}
    files.update(inventory(project, PLUGIN / 'Source'))
    for path in ('Sanctuary.uproject', PLUGIN / 'SanctuaryFallRecovery.uplugin', MODULES,
                 MODULES.with_name('UnrealEditor-SanctuaryFallRecovery.dll'), MODULES.with_name('UnrealEditor.uclasses')):
        files[Path(path).as_posix()] = digest(project / path)
    if (project / 'Plugins').exists() and {p.name for p in (project / 'Plugins').iterdir() if p.is_dir()} != {PLUGIN.name}:
        raise RuntimeError('Unexpected plugin in the native input project')
    return files


def build_products(info):
    identity = tuple(info[key] for key in ('TargetName', 'Configuration', 'Platform', 'Project'))
    if identity != ('Sanctuary', 'Shipping', 'Win64', '../../Sanctuary.uproject'):
        raise RuntimeError('Expected the portable Win64 Shipping target receipt')
    prefix = '$(ProjectDir)/Binaries/Win64/'
    products = [item['Path'] for item in info['BuildProducts'] if item['Type'] != 'SymbolFile']
    local_deps = {item['Path'] for item in info['RuntimeDependencies'] if item['Path'].startswith(prefix)}
    if (not all(re.fullmatch(r'\$\(ProjectDir\)/Binaries/Win64/[A-Za-z0-9_./-]+', path)
                and '..' not in Path(path).parts for path in products) or not local_deps <= set(products)):
        raise RuntimeError('Unexpected or missing project-local native build input')
    return [Path(path.removeprefix('$(ProjectDir)/')) for path in products]


def paths(label):
    return (ROOT / f'.local/TradeCloudShipping-{label}', ROOT / f'.local/package-TradeCloudShipping-{label}', REPORT / label)


def credit_hashes(verified):
    return {'CREDITS.md': verified['credits'], **verified['retained_credits'], dev.NOTES: verified['supplemental']}


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open('rb') as src, destination.open('xb') as dst:
        shutil.copyfileobj(src, dst)


def verify_dev():
    dev.stage.guard(True)
    dev.identity()
    verified = receipt(dev.REPORT / 'package-identity.json')
    reopen = receipt(dev.REPORT / 'reopen.json')
    route = receipt(dev.REPORT / 'engine-walk-radeon/verified-window.json')
    if (verified['maps'] != reopen['maps'] or verified['asset'] != reopen['asset_sha256']
            or not all(entry['walk']['passed'] for entry in route.values())):
        raise RuntimeError('Expected the exact saved cloud variant with verified Development route checks')
    return verified


def cook(label):
    target, output, report = paths(label)
    if any(path.exists() for path in (target, output, report)):
        raise RuntimeError('Choose an unused build label; existing candidates are preserved')
    verified = verify_dev()
    source = dev.stage.TARGET
    donor = receipt(DONOR_REPORT / 'build.json')
    donor_runtime = receipt(DONOR_REPORT / 'radeon/verified.json')
    donor_archive = ROOT / '.local/package-NWShoreShipping-release/Windows'
    native_binary = donor['game_sha256']
    if (Path(donor['project']) != DONOR / 'Sanctuary.uproject' or Path(donor['game']) != donor_archive / 'Sanctuary' / GAME
            or not donor_runtime['startup_and_render_passed'] or donor_runtime['game_sha256'] != native_binary
            or digest(Path(donor['game'])) != native_binary or digest(DONOR / GAME) != native_binary):
        raise RuntimeError('The verified Northwest Shore Shipping donor changed')
    engine = Path(donor['engine'])
    editor = engine / 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    uat = engine / 'Engine/Build/BatchFiles/RunUAT.bat'
    native = native_inputs(source)
    if (not uat.is_file() or not editor.is_file() or native != native_inputs(DONOR)
            or receipt(source / MODULES)['BuildId'] != receipt(editor.with_name('UnrealEditor.modules'))['BuildId']):
        raise RuntimeError('Cooker and verified Shipping donor native inputs must match the cloud project')
    products = build_products(receipt(DONOR / TARGET_RECEIPT))
    game_files = {name.as_posix(): digest(DONOR / name) for name in [TARGET_RECEIPT, *products]}
    content = inventory(source, 'Content')
    credits = credit_hashes(verified)
    if any(digest(dev.package_file(dev.PAC['candidate'], name)) != checksum for name, checksum in credits.items()):
        raise RuntimeError('An attribution no longer matches the verified Development archive')

    target.mkdir()
    report.mkdir(parents=True)
    for name in (*native, *content):
        copy_file(source / name, target / name)
    for name in game_files:
        copy_file(DONOR / name, target / name)
    if native_inputs(target) != native or inventory(target, 'Content') != content:
        raise RuntimeError('The isolated Shipping project inputs differ from the validated inputs')

    project = target / 'Sanctuary.uproject'
    arguments = ['BuildCookRun', f'-project={project}', '-noP4', '-platform=Win64', '-clientconfig=Shipping',
                 '-skipbuild', '-skipbuildeditor', '-cook', '-stage', '-package', '-pak', '-archive', '-nodebuginfo',
                 f'-archivedirectory={output}', f'-unrealexe={editor}',
                 '-AdditionalCookerOptions=-NoTraceServer -UDPMESSAGING_TRANSPORT_ENABLE=0 -SkipZenStore',
                 '-utf8output', '-unattended']
    inputs = dict(project=str(project), source=str(source), donor=str(DONOR), engine=str(engine), archive=str(output),
                  source_and_staged_maps=verified['maps'], saved_treatment_asset=verified['asset'],
                  donor_game_sha256=native_binary, same_native_input_count=len(native), same_saved_input_count=len(content),
                  verified_native_input_hashes=native, verified_shipping_product_hashes=game_files,
                  packaging_arguments=arguments, direct_native_rebuild=False)
    west.write_json(report / 'inputs.json', inputs)
    log = report / 'build-cook-run.log'
    print(f'Cooking verified Trade Clouds content with Unreal AutomationTool. Log {log}', flush=True)
    with log.open('xb') as stream:
        subprocess.run([str(uat), *arguments], stdout=stream, stderr=subprocess.STDOUT, check=True)
    if (native_inputs(target) != native or inventory(target, 'Content') != content
            or inventory(source, 'Content') != content):
        raise RuntimeError('Cook changed verified source or staging inputs')
    windows = output / 'Windows'
    game = windows / 'Sanctuary' / GAME
    bootstrap = windows / 'Sanctuary.exe'
    if digest(game) != native_binary or digest(bootstrap) != donor['bootstrap_sha256']:
        raise RuntimeError('The Shipping native executable or bootstrap does not match its exact verified donor')
    for name, checksum in credits.items():
        for folder in (windows, game.parent):
            copy_file(dev.package_file(dev.PAC['candidate'], name), folder / name)
            if digest(folder / name) != checksum:
                raise RuntimeError(f'Packaged attribution differs: {name}')
    west.write_json(report / 'build.json', {**inputs, 'game': str(game), 'game_sha256': native_binary,
                    'bootstrap_sha256': digest(bootstrap), 'credits': credits})
    print(bootstrap, flush=True)


def input_contract(target, cooked, manifest):
    prior = ROOT / 'reports/local/m01-northwest-launcher/configured-input.json'
    mappings = receipt(prior)
    blueprint_files = ('FirstPerson/Blueprints/BP_FirstPersonPlayerController',
                       'FirstPerson/Blueprints/BP_FirstPersonCharacter', 'FirstPerson/Blueprints/BP_FirstPersonGameMode',
                       'GeneratedLocal/UI/BP_SanctuaryLocationHUD', 'GeneratedLocal/UI/WBP_Information')
    prior_cooked = archive.cooked_content(DONOR)
    names = [name for name in cooked if name.removesuffix(Path(name).suffix) in blueprint_files]
    if (Path(mappings['project']) != DONOR or not names or any(name not in manifest for name in names if name.endswith('.uasset'))
            or any(cooked[name] != prior_cooked.get(name) for name in names)
            or not all(f'{resource}.uasset' in names for resource in blueprint_files)):
        raise RuntimeError('The prior input inspection does not apply to these exact cooked gameplay assets')
    templates = inventory(target, TEMPLATE_INPUT)
    if not all((TEMPLATE_INPUT / f'{context}.uasset').as_posix() in templates for context in ('IMC_Default', 'IMC_MouseLook')):
        raise RuntimeError('Expected cooked Enhanced Input context assets')
    if templates != inventory(DONOR, TEMPLATE_INPUT):
        raise RuntimeError('Cooked template input assets differ from the inspected Northwest input assets')
    default = mappings['enhanced_input']['/Game/Input/IMC_Default']
    mouse = mappings['enhanced_input']['/Game/Input/IMC_MouseLook']
    legacy = (target / 'Config/DefaultInput.ini').read_text(encoding='utf-8-sig')
    if (not set('WASD') <= {row['key'] for row in default if row['action'] == 'IA_Move'}
            or {'action': 'IA_Jump', 'key': 'SpaceBar'} not in default
            or {'action': 'IA_MouseLook', 'key': 'Mouse2D'} not in mouse
            or not all(line in legacy.splitlines() for line in mappings['legacy_keyboard_look'])):
        raise RuntimeError('Expected WASD, mouse look, Space and inherited arrow-key mappings')
    return {'mapped_input': mappings, 'matched_cooked_gameplay_file_count': len(names),
            'matched_cooked_input_file_count': len(templates), 'previous_inspection_sha256': digest(prior),
            'limitations': 'Cooked control asset identity and inherited read-only mapping inspection. No physical input was used.'}


def check(label, run):
    target, output, report = paths(label)
    run = report / run
    verified = verify_dev()
    build = receipt(report / 'build.json')
    windows = output / 'Windows'
    game = windows / 'Sanctuary' / GAME
    donor = receipt(DONOR_REPORT / 'build.json')
    expected_credits = credit_hashes(verified)
    if (Path(build['project']) != target / 'Sanctuary.uproject' or Path(build['source']) != dev.stage.TARGET
            or Path(build['archive']) != output or Path(build['game']) != game or Path(build['donor']) != DONOR
            or digest(game) != donor['game_sha256'] or build['game_sha256'] != donor['game_sha256']
            or build['bootstrap_sha256'] != donor['bootstrap_sha256'] or build['credits'] != expected_credits
            or build['direct_native_rebuild'] or native_inputs(target) != native_inputs(dev.stage.TARGET)
            or inventory(target, 'Content') != inventory(dev.stage.TARGET, 'Content')):
        raise RuntimeError('Unexpected saved Trade Clouds content, bootstrap, game binary, or credit inputs')
    for folder in (windows, game.parent):
        if any(digest(folder / name) != checksum for name, checksum in expected_credits.items()):
            raise RuntimeError(f'Shipping attribution changed: {folder}')
    run.mkdir()
    with patch.object(shipping, 'REQUIRED_CONTENT', OBJECTS):
        _, containers = shipping.verify_archive({**build, 'credits_sha256': expected_credits['CREDITS.md']}, run)
    cooked = archive.cooked_content(target)
    manifest = archive.package_content(windows, Path(build['engine']))
    if (cooked != archive.cooked_content(dev.stage.TARGET)
            or manifest != archive.package_content(dev.PAC['candidate'], Path(build['engine']))):
        raise RuntimeError('Fresh Shipping cook or actual IoStore contents differ from validated Development assets')
    west.write_json(run / 'input-contract.json', input_contract(target, cooked, manifest))
    west.write_json(run / 'asset-identity.json', dict(project_cooked_asset_file_count=len(cooked), project_cooked_assets=cooked,
                    project_iostore_entry_count=len(manifest), project_iostore_entries=manifest,
                    archives=containers, game_sha256=digest(game), credits=expected_credits))
    print(f'Matched {len(cooked)} cooked project files and {len(manifest)} project IoStore entries; input mappings retained', flush=True)
    scenes, images = {}, {}
    for scene in shipping.LEVELS:
        scenes[scene], images[scene] = shipping.capture(run / scene, scene, game)
        print(f'{scene}: exact Win64 Shipping binary rendered 1080p with zero sampled process socket rows', flush=True)
    comparison = shipping.validate_distinct_scenes(**images)
    if digest(game) != build['game_sha256']:
        raise RuntimeError('The owned Shipping executable changed during native tests')
    west.write_json(run / 'verified.json', dict(startup_and_render_passed=True, binary=build['game_sha256'], scenes=scenes,
                    comparison=comparison, archives=containers,
                    limitations='Native renders and sampled process sockets. No physical controls, listening, displayed frame rate, '
                                'disconnected-network operation, or owner visual acceptance was tested.'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('cook', 'check'))
    parser.add_argument('--build', default='candidate')
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', label) for label in (args.build, args.run)):
        parser.error('Use simple build and run labels')
    if args.action == 'cook':
        cook(args.build)
    else:
        check(args.build, args.run)
