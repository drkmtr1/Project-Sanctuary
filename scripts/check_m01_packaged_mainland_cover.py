"""Compare the saved softer mainland material package against exact Popoiʻa Development."""

import argparse
import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import numpy as np

import check_m01_packaged_e410_apron as engine
import check_m01_packaged_popoia_scrub as previous
import check_m01_packaged_park_planting as visual
import stage_m01_mainland_cover_candidate as stage
from check_m01_dry_wedge_lighting import read_image


ROOT, REPORT, WEST = stage.ROOT, stage.REPORT, stage.WEST
native, digest = previous.native, stage.digest
PACKAGES = {'baseline': previous.PACKAGES['candidate'], 'candidate': ROOT / f'.local/package-{stage.NAME}/Windows'}
SUPPLEMENT = 'MAINLAND-COVER-ATTRIBUTION.md'
ISLAND_SUPPLEMENT = 'POPOIA-ATTRIBUTION.md'
ATTRIBUTION = """# Mainland canopy material supplement

The bounded, illustrative mainland surfacing uses the NOAA Office for Coastal Management [2021 Honolulu C-CAP High-Resolution Canopy](https://ocmgeodatastor1.blob.core.windows.net/ccap/bulk_download/C-CAP_High-Resolution_Data/Initial_C-CAP_High-Resolution_Land_Cover_Layers/Canopy/Pacific/index.html), accessed December 2026, with dry-neighbourhood support from the existing NOAA 10335 NAVD88 elevation data. The treated areas are guided by mixed forest and scrub canopy density. Plant positions, heights, species, ground cover beneath the canopy and current land cover are unknown. The artistic surfacing retains the original terrain and approximate ocean levels.

The graph reuses the existing Rob Tuytel [Aerial Grass Rock](https://polyhaven.com/a/aerial_grass_rock) and Charlotte Baglioni [Sand 03](https://polyhaven.com/a/sand_03) by Poly Haven, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The [Kailua lifeguard image](https://commons.wikimedia.org/wiki/File:Hawaii_Lifeguard_Post.JPG) by Cristo Vlahos, CC BY-SA 3.0, remains local comparison research, with camera and timing differences.

Local development build. Review applicable C-CAP use and redistribution terms before sharing derived materials.
"""


def package_file(package, name):
    return (package / native.BINARY).parent / name


def prepare():
    clone = stage.guard(True)
    reopened = WEST.read_json(REPORT / 'reopen.json')
    earlier = WEST.read_json(previous.OUTPUT / 'package-identity.json')
    game = clone['source_identity']['exe']
    if (WEST.hashes(stage.TARGET) != reopened['maps'] or reopened['scale'] != stage.SOFT_SCALE
            or not all(row['exact_water'] and row['exact_scene_geometry'] for row in reopened['results'].values())
            or any(digest(package / native.BINARY) != game for package in PACKAGES.values())):
        raise RuntimeError('Expected the independently reopened softer maps and the same native Development executable')
    archives = {mode: native.pak_hashes(package) for mode, package in PACKAGES.items()}
    if archives['baseline'] != earlier['archives']['candidate'] or archives['baseline'] == archives['candidate']:
        raise RuntimeError('The exact Popoiʻa archive and new archive are required')
    credits = digest(native.CREDITS)
    if earlier['credits'] != credits or any(digest(package_file(p, 'CREDITS.md')) != credits for p in PACKAGES.values()):
        raise RuntimeError('Existing package credits changed')
    island = package_file(PACKAGES['baseline'], ISLAND_SUPPLEMENT)
    if digest(island) != earlier['supplement']:
        raise RuntimeError('Expected the original Popoiʻa credits')

    studied = dict(engine.PROTECTED)
    studied[Path('Content/GeneratedLocal/M01PopoiaScrubQA')] = tuple(path.stem for path in stage.popoia.ASSETS)
    studied[Path('Content/ThirdPartyLocal/PolyHaven/AerialGrassRock')] = (
        'aerial_grass_rock_diff_2k', 'aerial_grass_rock_nor_dx_2k', 'aerial_grass_rock_rough_2k')
    # Include each saved surface mesh or existing material that receives the overlay.
    receivers = WEST.read_json(REPORT / 'day-modified-slots.json')
    for actor in WEST.read_json(stage.REOPENED / 'day-scene.json')['meshes']:
        if actor['label'] in receivers:
            package, stem = actor['asset'].split('.')
            folder = Path(package.replace('/Game/', 'Content/')).parent
            studied[folder] = tuple(sorted(set(studied.get(folder, ())) | {stem}))
    original = Path('Content/GeneratedLocal/M01ShoreTransitionQA')
    studied[original] = tuple(sorted(set(studied.get(original, ())) | {'M_ParkLawn_CentralShore'}))
    retained = {}
    for folder, stems in studied.items():
        for stem in stems:
            before, after = [engine.files(project, folder, stem) for project in (stage.SOURCE, stage.TARGET)]
            if not before or before != after:
                raise RuntimeError(f'Existing cooked terrain, island, material, water or surf changed at {folder / stem}')
            retained.update({(folder / name).as_posix(): checksum for name, checksum in before.items()})
    added = {}
    for asset in stage.ASSETS:
        cooked = engine.files(stage.TARGET, asset.parent, asset.stem)
        if not cooked or engine.files(stage.SOURCE, asset.parent, asset.stem):
            raise RuntimeError(f'The softer material or guide did not cook independently: {asset}')
        added[asset.as_posix()] = cooked
    for scene, path in stage.ROUTE.MAPS.items():
        before, after = [engine.files(project, path.parent, path.stem) for project in (stage.SOURCE, stage.TARGET)]
        if not before or not after or before == after:
            raise RuntimeError(f'The separate {scene} material assignment did not cook')

    candidate = PACKAGES['candidate']
    with package_file(candidate, ISLAND_SUPPLEMENT).open('xb') as destination, island.open('rb') as source:
        shutil.copyfileobj(source, destination)
    supplement = package_file(candidate, SUPPLEMENT)
    with supplement.open('x', encoding='utf-8') as stream:
        stream.write(ATTRIBUTION)
    WEST.write_json(REPORT / 'package-identity.json', dict(maps=reopened['maps'], assets=reopened['assets'], game=game,
                    archives=archives, credits=credits, island_credits=earlier['supplement'], supplement=digest(supplement),
                    retained=retained, added=added))


def verify_identity():
    record = WEST.read_json(REPORT / 'package-identity.json')
    if (WEST.hashes(stage.TARGET) != record['maps']
            or any(digest(stage.TARGET / name) != expected for name, expected in record['assets'].items())
            or digest(package_file(PACKAGES['candidate'], SUPPLEMENT)) != record['supplement']):
        raise RuntimeError('A saved mainland asset or its attribution changed')
    for mode, package in PACKAGES.items():
        if (native.pak_hashes(package) != record['archives'][mode] or digest(package / native.BINARY) != record['game']
                or digest(package_file(package, 'CREDITS.md')) != record['credits']
                or digest(package_file(package, ISLAND_SUPPLEMENT)) != record['island_credits']):
            raise RuntimeError(f'The verified {mode} package, executable or credits differ')


def catalog(output):
    required = ('L_BeachPreview', 'L_BeachMorning', 'M_MainlandCoverTrial', 'T_MainlandCanopyGuide',
                'SM_PopoiaScrubTrial', 'M_PopoiaScrubApprox', 'MI_ShoreWash_Varied', 'SeaWaves_Loop')
    tool = Path('C:/UE59Sanctuary/Engine/Binaries/Win64/UnrealPak.exe')
    container = PACKAGES['candidate'] / native.CONTENT / 'Sanctuary-Windows.utoc'
    data = subprocess.run([str(tool), str(container), '-List', '-NoTraceServer'], check=True,
                          capture_output=True, text=True, errors='replace',
                          creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
    paths = [f'/{name}.{"umap" if name.startswith("L_") else "uasset"}"' for name in required]
    rows = [line for line in data.stdout.splitlines() if any(path in line for path in paths)]
    missing = [path for path in paths if not any(path in line for line in rows)]
    if missing:
        raise RuntimeError(f'The candidate IoStore catalog is missing expected assets: {missing}')
    with (output / 'iostore-content.txt').open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(rows) + '\n')


def pixels(output, scene, name, camera):
    if name == 'close-ribbon':
        # Reproject the authored 55° close-view samples into the native 90° package camera.
        proof = WEST.read_json(stage.trial.REPORT / 'closer-cover/closer-measures.json')['scenes'][scene]
        ratio = np.tan(np.deg2rad(55. / 2.)) / np.tan(np.deg2rad(camera['fov'] / 2.))
        regions = {label: [(.5 + (u - .5) * ratio, .5 + (v - .5) * ratio * (1920. / 1080.) / (1014. / 550.))
                           for row in record['points'] for u, v in [row['uv']]]
                   for label, record in proof.items()}
    else:
        known = {'spawn': (.18, .57), 'popoia': (.49, .52), 'west-bank': (.18, .57), 'central-shore': (.18, .57),
                 'northwest-shore': (.35, .55)}
        regions = {'control_window': [known[name]]}
    images = [read_image(output / f'{scene}-{mode}' / f'{name}.png') for mode in PACKAGES]
    a, b = [image.astype(float) for image in images]
    height, width = a.shape[:2]
    result = {}
    for label, positions in regions.items():
        windows = []
        for u, v in positions:
            x, y = int(u * width), int(v * height)
            windows.append(b[y-2:y+3, x-2:x+3] - a[y-2:y+3, x-2:x+3])
        if windows:
            difference = np.concatenate(windows, axis=1)
            result[label] = {'projected_points': len(positions), 'median_abs_RGB_delta': float(np.median(abs(difference))),
                             'median_luma_delta': float(np.median(difference @ [.2126, .7152, .0722]))}
    return result


def views(output):
    evidence = {}
    for scene, scene_data in WEST.read_json(REPORT / 'reopen.json')['results'].items():
        plan = dict(scene_data['views'])
        east, north, surface, heading, pitch = plan['close-ribbon']
        # The verified native capsule settles 11.5 cm above this sloping point trace.
        # Use its observed grounded feet for the plan while retaining the exact same XY and view.
        grounded_feet = 2.523
        if not .10 < grounded_feet - surface < .13:
            raise RuntimeError('The certified close camera no longer matches the observed capsule contact')
        plan['close-ribbon'] = (east, north, grounded_feet, heading, pitch)
        actual = {}
        for mode, package in PACKAGES.items():
            actual[mode] = visual.views(output / f'{scene}-{mode}', scene, plan, package)
            print(f'{scene} {mode} grounded native 1080p views captured', flush=True)
        metrics = {}
        for name, before in actual['baseline'].items():
            after = actual['candidate'][name]
            if max(abs(before[key] - after[key]) for key in ('E', 'N', 'feet', 'eye', 'azimuth', 'pitch', 'fov')) > .02:
                raise RuntimeError(f'The paired native camera moved at {scene}/{name}')
            metrics[name] = pixels(output, scene, name, before)
        evidence[scene] = {'positions': actual, 'image_metrics': metrics}
    WEST.write_json(output / 'comparison.json', evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'catalog', 'views', 'motion', 'engine-walk', 'dimensions'))
    parser.add_argument('--run', default='radeon')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple run label')
    if args.action == 'prepare':
        prepare()
        return
    verify_identity()
    output = REPORT / f'{args.action}-{args.run}'
    output.mkdir()
    if args.action == 'catalog':
        catalog(output)
    elif args.action == 'views':
        views(output)
    elif args.action == 'motion':
        with patch.object(previous, 'PACKAGES', PACKAGES):
            previous.motion(output)
    elif args.action == 'dimensions':
        native.renderer_dimensions(PACKAGES['candidate'], output / 'candidate')
    else:
        with patch.object(engine, 'PACKAGES', PACKAGES):
            engine.engine_walk(output)
    verify_identity()


if __name__ == '__main__':
    main()
