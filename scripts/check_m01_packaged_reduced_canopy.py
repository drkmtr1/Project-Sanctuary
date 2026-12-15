"""Compare separate ParkFive and north/central canopy Development packages."""

import argparse
import re
import shutil

import check_m01_packaged_park_planting as park_package
import check_m01_reduced_canopy as reduced


OUTPUT, ROOT, SOURCE, TARGET = reduced.OUTPUT, reduced.ROOT, reduced.SOURCE, reduced.TARGET
native, west, digest = park_package.native, reduced.west, reduced.park.digest
PACKAGES = {'baseline': park_package.PACKAGES['candidate'],
            'candidate': ROOT / f'.local/package-{reduced.NAME}/Windows'}


def cooked_assets(project):
    files = park_package.cooked_assets(project)
    root = project / park_package.COOKED
    for name in ('IslandTree01', 'IslandTree02'):
        path = root / 'Content/ThirdPartyLocal/PolyHaven' / name
        matches = {item.relative_to(root).as_posix(): digest(item) for item in path.rglob('*') if item.is_file()}
        if not any(key.endswith(f'/SM_{name}.uasset') for key in matches):
            raise RuntimeError(f'The existing credited {name} mesh is missing from the cook')
        files.update(matches)
    return files


def prepare():
    park_package.require_identity()
    guarded = reduced.guard(saved=True)
    loaded = west.read_json(OUTPUT / 'reopen.json')
    credits = digest(native.CREDITS)
    if (west.hashes(TARGET) != loaded['maps']
            or any(digest(package / native.BINARY) != guarded['binary']
                   or digest((package / native.BINARY).parent / 'CREDITS.md') != credits
                   for package in PACKAGES.values())):
        raise RuntimeError('Expected the exact reopened maps and shared native binary and credits')
    original, current = (cooked_assets(project) for project in (SOURCE, TARGET))
    if original != current:
        raise RuntimeError('Existing cooked vegetation, shoreline and water packages changed')
    maps = {}
    for scene, relative in reduced.route.MAPS.items():
        entries = {mode: {item.name: digest(item) for item in
                          (project / park_package.COOKED / relative.parent).glob(relative.stem + '.*') if item.is_file()}
                   for mode, project in zip(PACKAGES, (SOURCE, TARGET))}
        if not all(entries.values()) or entries['baseline'] == entries['candidate']:
            raise RuntimeError(f'Expected two distinct cooked {scene} maps')
        maps[scene] = entries
    archives = {mode: native.pak_hashes(path) for mode, path in PACKAGES.items()}
    baseline = west.read_json(park_package.OUTPUT / 'package-identity.json')['archives']['candidate']
    if archives['baseline'] != baseline or archives['candidate'] == baseline:
        raise RuntimeError('Expected the original ParkFive archive and a separate canopy package')
    west.write_json(OUTPUT / 'package-identity.json', dict(binary=guarded['binary'], credits=credits,
        maps=loaded['maps'], archives=archives, cooked_assets=original, cooked_maps=maps))


def require_identity():
    receipt = west.read_json(OUTPUT / 'package-identity.json')
    if west.hashes(TARGET) != receipt['maps']:
        raise RuntimeError('The saved canopy maps changed')
    for mode, package in PACKAGES.items():
        executable = package / native.BINARY
        if (digest(executable) != receipt['binary'] or native.pak_hashes(package) != receipt['archives'][mode]
                or digest(executable.parent / 'CREDITS.md') != receipt['credits']):
            raise RuntimeError(f'The verified {mode} package changed')


def screenshots(output):
    cameras = west.read_json(OUTPUT / 'reopen.json')['cameras']
    results = {}
    for scene, plan in cameras.items():
        recorded = {}
        for mode, package in PACKAGES.items():
            frames = output / f'{scene}-{mode}'
            recorded[mode] = park_package.views(frames, scene, plan, package)
            for name in plan:
                shutil.copy2(frames / f'{name}.png', output / f'{scene}-{name}-{mode}.png')
            print(scene, mode, len(recorded[mode]), 'native grounded 1080p views', flush=True)
        for name in plan:
            a, b = (recorded[mode][name] for mode in PACKAGES)
            if max(abs(a[key] - b[key]) for key in ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov')) > .02:
                raise RuntimeError(f'The matched grounded camera changed at {scene} {name}')
        reduced.panels(output, scene, ('north-close', 'central-close'), PACKAGES, 640)
        reduced.panels(output, scene, ('north', 'central', 'shore-control'), PACKAGES, 640)
        results[scene] = recorded
    west.write_json(output / 'comparison.json', results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'views', 'walk', 'dimensions'))
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple run label')
    if args.action == 'prepare':
        prepare()
        return
    require_identity()
    output = OUTPUT / f'{args.action}-{args.run}'
    output.mkdir()
    if args.action == 'views':
        screenshots(output)
    elif args.action == 'walk':
        for mode, package in PACKAGES.items():
            native.moving_walk(package, output / mode)
            print(mode, 'native walk complete', flush=True)
        west.write_json(output / 'common-window.json', native.common_walk_window(output))
    else:
        native.renderer_dimensions(PACKAGES['candidate'], output / 'candidate')


if __name__ == '__main__':
    main()
