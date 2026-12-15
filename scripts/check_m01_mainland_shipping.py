"""Verify the standalone softer-canopy Shipping archive and fresh native startup maps."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from unittest.mock import patch

import check_m01_northwest_shipping as shipping
import check_m01_packaged_mainland_cover as development


ROOT = development.ROOT
REPORT = ROOT / 'reports/local/m01-mainland-shipping'
WEST, digest = development.WEST, development.digest
CONTENT = Path('Saved/Cooked/Windows/Sanctuary/Content')
CONTAINER = Path('Sanctuary/Content/Paks/Sanctuary-Windows.utoc')
ASSET_EXTENSIONS = {'.uasset', '.umap', '.uexp', '.ubulk', '.uptnl'}
REQUIRED = (*shipping.REQUIRED_CONTENT, 'M_MainlandCoverTrial.uasset', 'T_MainlandCanopyGuide.uasset',
            'SM_PopoiaScrubTrial.uasset', 'M_PopoiaScrubApprox.uasset', 'MI_ShoreWash_Varied.uasset')


def cooked_content(project):
    folder = project / CONTENT
    return {p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob('*')
            if p.is_file() and p.suffix.lower() in ASSET_EXTENSIONS}


def package_content(package, editor):
    tool = editor / 'Engine/Binaries/Win64/UnrealPak.exe'
    reply = subprocess.run([str(tool), str(package / CONTAINER), '-List', '-NoTraceServer'],
                           check=True, capture_output=True, text=True, errors='replace',
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
    pattern = (r'"\.\./\.\./\.\./Sanctuary/Content/([^"\r\n]+\.(?:uasset|umap|uexp|ubulk|uptnl))"'
               r'[^\r\n]*?size: (\d+) bytes, hash: ([a-f0-9]+)')
    rows = re.findall(pattern, reply.stdout)
    result = {name: {'bytes': int(size), 'io_hash': checksum} for name, size, checksum in rows}
    if not result or len(result) != len(rows):
        raise RuntimeError('Expected one IoStore manifest entry per packaged project asset file')
    return result


def verify(build, build_label, output):
    target = ROOT / '.local' / f'MainlandCoverShipping-{build_label}'
    archive = ROOT / '.local' / f'package-MainlandCoverShipping-{build_label}'
    source = development.stage.TARGET
    donor = json.loads((ROOT / 'reports/local/m01-northwest-shipping/release/build.json').read_text(encoding='utf-8-sig'))
    prior = ROOT / '.local/NWShoreShipping-release'
    stage = development.stage.guard(True)
    development.verify_identity()
    if (Path(build['project']) != target / 'Sanctuary.uproject' or Path(build['source']) != source
            or Path(build['archive']) != archive or Path(build['donor']) != prior
            or build['game_sha256'] != donor['game_sha256'] or build['donor_game_sha256'] != donor['game_sha256']
            or digest(Path(donor['game'])) != donor['game_sha256'] or build['direct_native_rebuild']
            or development.WEST.hashes(prior) != stage['source_identity']['shipping_maps']):
        raise RuntimeError('Unexpected Shipping donor, clone, package, or prior Shipping map changes')
    after = development.stage.popoia.inventory(target)
    if after != development.stage.popoia.inventory(source):
        raise RuntimeError('A Shipping source asset or configuration changed between verified projects')
    windows = archive / 'Windows'
    game = Path(build['game'])
    if game != windows / 'Sanctuary/Binaries/Win64/Sanctuary-Win64-Shipping.exe':
        raise RuntimeError('Unexpected Shipping executable entry point')
    reference = WEST.read_json(development.REPORT / 'package-identity.json')
    expected_credits = {'CREDITS.md': reference['credits'], development.ISLAND_SUPPLEMENT: reference['island_credits'],
                        development.SUPPLEMENT: reference['supplement']}
    if build['credits'] != expected_credits:
        raise RuntimeError('Shipping attributions differ from the verified Development package')
    for folder in (windows, game.parent):
        if any(digest(folder / name) != checksum for name, checksum in expected_credits.items()):
            raise RuntimeError(f'Missing or changed Shipping attributions: {folder}')
    with patch.object(shipping, 'REQUIRED_CONTENT', REQUIRED):
        verified_game, archives = shipping.verify_archive({**build, 'credits_sha256': expected_credits['CREDITS.md']}, output)
    if verified_game != game or digest(game) != donor['game_sha256']:
        raise RuntimeError('The game to be run must be the exact validated Shipping executable')
    matching_cooked = cooked_content(source)
    if not matching_cooked or matching_cooked != cooked_content(target):
        raise RuntimeError('Fresh Shipping cooked content differs from validated Development asset contents')
    matching_package = package_content(windows, Path(build['engine']))
    if matching_package != package_content(development.PACKAGES['candidate'], Path(build['engine'])):
        raise RuntimeError('Shipping IoStore project content differs from validated Development project content')
    detail = {'project_cooked_asset_file_count': len(matching_cooked), 'project_cooked_assets': matching_cooked,
              'project_iostore_entry_count': len(matching_package), 'project_iostore_entries': matching_package,
              'archive_sha256': archives, 'game_sha256': build['game_sha256'], 'credits': expected_credits}
    WEST.write_json(output / 'asset-identity.json', detail)
    return game, detail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', default='candidate')
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', label) for label in (args.build, args.run)):
        parser.error('Use an existing simple build label and an unused simple run label')
    base = REPORT / args.build
    build = json.loads((base / 'build.json').read_text(encoding='utf-8-sig'))
    output = base / args.run
    output.mkdir()
    game, identity = verify(build, args.build, output)
    receipts, images = {}, {}
    for scene in shipping.LEVELS:
        receipts[scene], images[scene] = shipping.capture(output / scene, scene, game)
        print(f'{scene}: exact Win64 Shipping executable rendered native 1080p; sampled process sockets clear', flush=True)
    comparison = shipping.validate_distinct_scenes(**images)
    if digest(game) != identity['game_sha256']:
        raise RuntimeError('Shipping executable changed during runtime checks')
    WEST.write_json(output / 'verified.json', dict(startup_and_render_passed=True, binary=identity['game_sha256'],
                    scenes=receipts, comparison=comparison, archives=identity['archive_sha256'],
                    limitations='The exact Shipping game rendered with fresh per-map profiles and native movie capture. '
                                'Process socket snapshots are sampled. Physical input, audible audio, displayed FPS, '
                                'and fully disconnected operation remain unverified.'))


if __name__ == '__main__':
    main()
