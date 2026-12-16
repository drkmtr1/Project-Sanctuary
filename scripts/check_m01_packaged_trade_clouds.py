"""Validate the saved shallow-cloud package against the exact MainlandCoverSoft development archive."""

import argparse
import re
import shutil
from pathlib import Path
from unittest.mock import patch

import numpy as np

import check_m01_mainland_shipping as archive
import check_m01_packaged_central_shore as shore
import check_m01_packaged_mainland_cover as previous
import stage_m01_trade_cloud_candidate as stage
from check_m01_dry_wedge_lighting import read_image


ROOT, REPORT, WEST, digest = stage.ROOT, stage.REPORT, stage.WEST, stage.digest
engine, native, visual = previous.engine, previous.native, previous.visual
PAC = {'baseline': previous.PACKAGES['candidate'], 'candidate': ROOT / f'.local/package-{stage.NAME}/Windows'}
NOTES = 'TRADE-CLOUD-ATTRIBUTION.md'
INHERITED_CREDITS = {previous.SUPPLEMENT: 'supplement', previous.ISLAND_SUPPLEMENT: 'island_credits'}
ATTRIBUTION = """# Windward shallow-cloud supplement

Kailua’s in-game cloud layer is an artistic trade-wind-weather approximation using the stock Unreal Engine volumetric cloud material, profile and textures. The variant adds a local material instance with no imported textures. Layer altitude is informed by regional Hawaiian studies on the lifting condensation level and shallow windward cloud tops. Coverage, layout, density, actual day and dawn illumination differences, and every individual cloud are artistic settings rather than observed weather conditions at the referenced locations or times.

[Hawaiian seasonal and diurnal cloud cover assessment](https://journals.ametsoc.org/doi/10.1175/JCLI-D-15-0088.1) and [CALIPSO low-cloud structure over the Hawaiian Islands](https://agupubs.onlinelibrary.wiley.com/doi/full/10.1002/2014JD022410).

Local evaluation considers two CC BY-SA 3.0 photographs by Cristo Vlahos, [Kailua lifeguard post](https://commons.wikimedia.org/wiki/File:Hawaii_Lifeguard_Post.JPG) and [The Moks from Lanikai](https://commons.wikimedia.org/wiki/File:The_Moks_from_Lanikai.JPG). Both reference files remain in local research; the game ships no photographic sky content from them.
"""


def package_file(package, name):
    return (package / native.BINARY).parent / name


def asset_boundary(source, target):
    added = target.pop(stage.ASSET.relative_to('Content').as_posix(), None)
    treats = {p.as_posix() for p in stage.ROUTE.MAPS.values()}
    maps = {}
    for relative in sorted(treats):
        name = relative.removeprefix('Content/')
        base, new = source.pop(name, None), target.pop(name, None)
        if base is None or new is None or base == new:
            raise RuntimeError(f'Both staged packages must contain the expected changed map: {relative}')
        maps[name] = {'baseline': base, 'candidate': new}
    return added, maps


def verified_content(package_paths):
    src, dst = [archive.cooked_content(project) for project in (stage.SOURCE, stage.TARGET)]
    added, changed = asset_boundary(src, dst)
    bulk = stage.ASSET.relative_to('Content').with_suffix('.uexp').as_posix()
    if added is None or src.keys() - dst.keys() or (dst.keys() - src.keys()) not in ({bulk}, set()):
        raise RuntimeError('The cooked cloud asset boundary contains an unexpected asset change')
    net = {name: dst.pop(name) for name in list(dst) if name not in src}
    if src != dst:
        # Cooked map export data carries the serialized new cloud transform and material reference.
        exports = {name.removeprefix('Content/').removesuffix('.umap') + '.uexp'
                   for name in (path.as_posix() for path in stage.ROUTE.MAPS.values())}
        changed_exports = {name for name in src if src[name] != dst[name]}
        if not changed_exports <= exports:
            raise RuntimeError(f'Unexpected cooked source changes: {sorted(changed_exports - exports)}')
        for name in sorted(changed_exports):
            changed[name] = {'baseline': src.pop(name), 'candidate': dst.pop(name)}
    if src != dst:
        raise RuntimeError('Retained cooked assets differ')
    source_build = WEST.read_json(stage.REPORT / 'install.json')['editor']['engineDirectory']
    editor = Path(source_build).parent
    files = {mode: archive.package_content(package, editor) for mode, package in package_paths.items()}
    in_archive, map_archive = asset_boundary(files['baseline'], files['candidate'])
    if in_archive is None or files['baseline'] != files['candidate']:
        raise RuntimeError('The actual IoStore package differs beyond the cloud material and the two maps')
    return {'unchanged_cooked_file_count': len(src), 'unchanged_iostore_count': len(files['baseline']),
            'material': added, 'new_cooked_parts': net, 'map_cooked_changes': changed,
            'material_in_archive': in_archive, 'map_archive_changes': map_archive}


def prepare():
    clone = stage.guard(True)
    expected = WEST.read_json(stage.REPORT / 'reopen.json')
    prior = WEST.read_json(previous.REPORT / 'package-identity.json')
    game = clone['original']['exe']
    if (WEST.hashes(stage.TARGET) != expected['maps'] or digest(stage.TARGET / stage.ASSET) != expected['asset_sha256']
            or any(digest(path / native.BINARY) != game for path in PAC.values())):
        raise RuntimeError('The verified maps, saved cloud material, or shared native executable differ')
    archives = {mode: native.pak_hashes(path) for mode, path in PAC.items()}
    if archives['baseline'] != prior['archives']['candidate'] or archives['baseline'] == archives['candidate']:
        raise RuntimeError('Expected exact MainlandCoverSoft content and the separate verified cloud archive')
    credits = digest(native.CREDITS)
    if prior['credits'] != credits or any(digest(package_file(path,'CREDITS.md')) != credits for path in PAC.values()):
        raise RuntimeError('The base project credits changed')
    content = verified_content(PAC)
    retained_credits = {}
    for name, key in INHERITED_CREDITS.items():
        source = package_file(PAC['baseline'], name)
        if digest(source) != prior[key]:
            raise RuntimeError(f'The exact inherited attribution differs: {name}')
        with source.open('rb') as upstream, package_file(PAC['candidate'], name).open('xb') as copy:
            shutil.copyfileobj(upstream, copy)
        retained_credits[name] = prior[key]
    with package_file(PAC['candidate'], NOTES).open('x', encoding='utf-8') as stream:
        stream.write(ATTRIBUTION)
    WEST.write_json(REPORT / 'package-identity.json', dict(maps=expected['maps'], asset=expected['asset_sha256'],
                   exe=game, archives=archives, content=content, credits=credits, retained_credits=retained_credits,
                   supplemental=digest(package_file(PAC['candidate'], NOTES))))


def identity():
    expected = WEST.read_json(REPORT / 'package-identity.json')
    if (WEST.hashes(stage.TARGET) != expected['maps'] or digest(stage.TARGET / stage.ASSET) != expected['asset']
            or digest(package_file(PAC['candidate'], NOTES)) != expected['supplemental']):
        raise RuntimeError('The saved maps, cloud asset or candidate credits changed')
    for mode, path in PAC.items():
        if (native.pak_hashes(path) != expected['archives'][mode] or digest(path / native.BINARY) != expected['exe']
                or digest(package_file(path,'CREDITS.md')) != expected['credits']
                or any(digest(package_file(path, name)) != checksum for name, checksum in expected['retained_credits'].items())):
            raise RuntimeError(f'The verified {mode} archive, game, or attributions changed')


def views(output):
    source = WEST.read_json(REPORT / 'reopen.json')['results']
    grounded = WEST.read_json(stage.PACKAGE_VIEWS)
    result = {}
    for scene in stage.SCENES:
        plan = dict(source[scene]['views'])
        east, north, _, heading, pitch = plan['close-ribbon']
        feet = grounded[scene]['positions']['baseline']['close-ribbon']['feet']
        plan['close-ribbon'] = (east, north, feet, heading, pitch)
        shots = {}
        for mode, package in PAC.items():
            shots[mode] = visual.views(output / f'{scene}-{mode}', scene, plan, package)
            print(f'{scene} {mode}: {len(plan)} native grounded frames at 1080p', flush=True)
        for name in plan:
            a, b = [shots[mode][name] for mode in PAC]
            if max(abs(a[key] - b[key]) for key in ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov')) > .02:
                raise RuntimeError(f'The live captured package camera differs at {scene}/{name}')
        result[scene] = shots
    WEST.write_json(output / 'comparison.json', result)


def sky_window_metrics(folder, frames, site):
    steps = []
    first = prior = None
    lower = 345 if site == 'ridge' else 235
    for frame in frames:
        array = read_image(folder / frame['image'])
        y = array[135:lower, 440:1480] @ [.2126, .7152, .0722]
        if first is None:
            first = y
        if prior is not None:
            steps.append(float(np.median(np.abs(y - prior))))
        prior = y
    return {'median_step_luma_change': float(np.median(steps)), 'p95_step_luma_change': float(np.percentile(steps,95)),
            'biggest_step_luma_change': max(steps), 'first_to_last_luma_change': float(np.median(abs(prior - first)))}


def motion(output):
    roof = (311.4, -79.4, 3.483, 121., .8)
    surf = (216., -17., 1.84631, 98., -14.)
    shore.REGIONS.update({'ridge': [[.18,.62],[.86,.62],[.86,.93],[.18,.93]],
                          'central': [[.10,.64],[.41,.50],[.67,.30],[.80,.43],[.69,.63],[.50,.91],[.19,.99],[.10,.99]]})
    result = {}
    for scene in stage.SCENES:
        for site, pose in (('central', surf), ('ridge', roof)):
            name = f'{site}-{scene}'
            shore.POSES[name] = (scene, *pose)
            rows, positions = {}, {}
            for mode, package in PAC.items():
                folder = output / f'{name}-{mode}'
                run = shore.capture(name, package, folder)
                positions[mode] = run['frames'][0]['pose']
                data = shore.analyze(name, folder, run)
                if data['frame_count'] != 60 or data['seconds'] < 14.5:
                    raise RuntimeError(f'Incomplete native motion hold: {name}/{mode}')
                rows[mode] = {'shoreline': data, 'sky_window': sky_window_metrics(folder, run['frames'], site)}
                print(f'{name} {mode}: 60 frames of live 1080p cloud/water motion', flush=True)
            if max(abs(a - b) for a, b in zip(*positions.values())) > .02:
                raise RuntimeError(f'The live cloud camera moved at {name}')
            result[name] = rows
    WEST.write_json(output / 'series.json', result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'views', 'motion', 'engine-walk', 'dimensions'))
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple native report label')
    if args.action == 'prepare':
        prepare()
        return
    identity()
    output = REPORT / f'{args.action}-{args.run}'
    output.mkdir()
    if args.action == 'views':
        views(output)
    elif args.action == 'motion':
        motion(output)
    elif args.action == 'dimensions':
        native.renderer_dimensions(PAC['candidate'], output / 'candidate')
    else:
        with patch.object(engine, 'PACKAGES', PAC):
            engine.engine_walk(output)
    identity()


if __name__ == '__main__':
    main()
