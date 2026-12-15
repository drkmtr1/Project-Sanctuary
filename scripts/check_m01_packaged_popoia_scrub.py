"""Validate the separate Popoiʻa Win64 Development archive on native Radeon."""

import argparse
from pathlib import Path
import re
import sys
from unittest.mock import patch

import numpy as np

import check_m01_packaged_e410_apron as engine
import check_m01_packaged_northwest_shoreline as previous_qa
import check_m01_packaged_park_planting as visual
import stage_m01_popoia_scrub_candidate as stage
from check_m01_dry_wedge_lighting import read_image


ROOT, OUTPUT, TARGET = stage.ROOT, stage.REPORT, stage.TARGET
west, digest, native, shoreline = stage.west, stage.digest, engine.native, engine.shoreline
PACKAGES = {'baseline': previous_qa.PACKAGES['candidate'], 'candidate': ROOT / f'.local/package-{stage.NAME}/Windows'}
ATTRIBUTION = """# Popoiʻa material supplement

NOAA Office for Coastal Management [2021 Honolulu C-CAP High-Resolution Canopy](https://ocmgeodatastor1.blob.core.windows.net/ccap/bulk_download/C-CAP_High-Resolution_Data/Initial_C-CAP_High-Resolution_Land_Cover_Layers/Canopy/Pacific/index.html), accessed December 2026. The package uses a feathered scrub tint derived from class 2 in the 1 m source window, sampled on an existing coarse NOAA terrain mesh. This is an illustrative color treatment based on dated canopy classes. Individual plant position, height, species and current cover are unknown.

Rob Tuytel’s [Aerial Grass Rock](https://polyhaven.com/a/aerial_grass_rock), Poly Haven, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), supplies the credited existing material inputs. The tested tint reuses this generic surface.

The [local comparison reference by Forest & Kim Starr](https://commons.wikimedia.org/wiki/File:Starr-050223-4240-Portulaca_lutea-habitat_and_view_Popoia-Kailua_Beach-Oahu_(24109935444).jpg) is dated February 23, 2005 and available under CC BY 3.0 US on Commons. The package only contains the game materials. The image remains in local research evidence.

Local development candidate. Review applicable C-CAP use and redistribution terms before sharing derived materials.
"""


def prepare():
    record = stage.guard(True)
    reopened = west.read_json(OUTPUT / 'reopen.json')
    baseline = west.read_json(previous_qa.OUTPUT / 'package-identity.json')
    if west.hashes(TARGET) != reopened['maps'] or any(digest(p / native.BINARY) != record['dev_binary'] for p in PACKAGES.values()):
        raise RuntimeError('The independently reopened maps and same Development native executable are required')
    archives = {mode: native.pak_hashes(p) for mode,p in PACKAGES.items()}
    if archives['baseline'] != baseline['archives']['candidate'] or archives['baseline'] == archives['candidate']:
        raise RuntimeError('The original package is no longer exact or the separate candidate did not cook')
    credits = digest(native.CREDITS)
    if baseline['credits'] != credits or any(digest((p/native.BINARY).parent/'CREDITS.md') != credits for p in PACKAGES.values()):
        raise RuntimeError('The established credits changed between packages')

    cases = dict(engine.PROTECTED)
    cases[Path('Content/GeneratedLocal/Materials')] = ('M_IslandRockApprox',)
    cases[Path('Content/ThirdPartyLocal/PolyHaven/AerialGrassRock')] = (
        'aerial_grass_rock_diff_2k', 'aerial_grass_rock_nor_dx_2k', 'aerial_grass_rock_rough_2k')
    retained = {}
    for folder, stems in cases.items():
        for stem in stems:
            before, after = [engine.files(project, folder, stem) for project in (stage.DEV, TARGET)]
            if not before or before != after:
                raise RuntimeError(f'Existing cooked material, audio, terrain or water differs: {folder / stem}')
            retained.update({(folder / name).as_posix(): checksum for name, checksum in before.items()})
    added = {}
    for asset in stage.ASSETS:
        staged = engine.files(TARGET, asset.parent, asset.stem)
        if not staged or engine.files(stage.DEV, asset.parent, asset.stem):
            raise RuntimeError(f'The isolated cooked scrub asset boundary failed for {asset}')
        added[asset.as_posix()] = staged
    for scene, path in stage.route.MAPS.items():
        before, after = [engine.files(project, path.parent, path.stem) for project in (stage.DEV, TARGET)]
        if not before or not after or before == after:
            raise RuntimeError(f'The relocated appearance is missing from the cooked {scene} map')
    cooked_dir = TARGET / engine.COOKED
    if (cooked_dir / 'Content/GeneratedLocal/M01PopoiaQA').exists():
        raise RuntimeError('The unsaved rock-only control entered the isolated cook')
    supplement = (PACKAGES['candidate']/native.BINARY).parent/'POPOIA-ATTRIBUTION.md'
    with supplement.open('x',encoding='utf-8') as stream:
        stream.write(ATTRIBUTION)
    west.write_json(OUTPUT/'package-identity.json',
                    dict(maps=reopened['maps'], assets=reopened['assets'], binary=record['dev_binary'],
                         archives=archives, credits=credits, supplement=digest(supplement), retained=retained, added=added))


def identity():
    result = west.read_json(OUTPUT/'package-identity.json')
    if (west.hashes(TARGET) != result['maps']
            or any(digest(TARGET / name) != sha for name,sha in result['assets'].items())
            or digest((PACKAGES['candidate']/native.BINARY).parent/'POPOIA-ATTRIBUTION.md') != result['supplement']):
        raise RuntimeError('Saved or packaged material identity changed')
    for mode, path in PACKAGES.items():
        if (native.pak_hashes(path) != result['archives'][mode] or digest(path/native.BINARY) != result['binary']
                or digest((path/native.BINARY).parent/'CREDITS.md') != result['credits']):
            raise RuntimeError(f'The {mode} package differs from its verified archive')


def image_metrics(output, scene, cameras):
    sys.path.insert(0, str(ROOT / 'pipeline'))
    from build_m01_popoia_scrub_mask import COARSE, read_mesh
    from measure_m01_popoia_scrub import pixel_comparison, regions_for

    data = west.read_json(stage.trial.MASK)
    v, f = read_mesh(COARSE)
    triangles = v[f]
    low, high = data['component_selection_EN_m']
    xy = triangles[:, :, :2]
    island = triangles[((xy.min(axis=1) >= low) & (xy.max(axis=1) <= high)).all(axis=1)]
    signatures = {tuple(tuple(v) for v in face) for face in data['scrub_face_signatures_ue_cm_0_01']}
    eligible = np.array([tuple(sorted(tuple(v) for v in face)) in signatures
                         for face in np.rint(island * [10000., -10000., 10000.]).astype(int).tolist()])
    assert eligible.sum() == data['scrub_faces']
    metrics = {}
    for name, original in cameras['baseline'].items():
        candidate = cameras['candidate'][name]
        if max(abs(original[key]-candidate[key]) for key in ('E','N','feet','eye','azimuth','pitch','fov')) > .02:
            raise RuntimeError(f'The packaged A/B camera moved at {scene}/{name}')
        images = [read_image(output/f'{scene}-{variant}'/f'{name}.png') for variant in PACKAGES]
        pose = (original['E'], original['N'], original['feet'] + original['eye'],
                (original['azimuth'] + 90.) % 360., original['pitch'], original['fov'])
        regions = regions_for(island, eligible, pose, images[0].shape)
        checks = {label: pixel_comparison(*images, mask) for label,mask in regions.items()}
        if name == 'popoia' and not checks['eligible_dry']:
            raise RuntimeError('The ground-level packaged camera does not resolve the verified island')
        metrics[name] = checks
    return metrics


def views(output):
    scenes = west.read_json(OUTPUT/'reopen.json')['results']
    evidence = {}
    for scene, result in scenes.items():
        positions = {}
        cameras = result['views']
        # The visual tool requires a launch height at least 1 m before it settles onto terrain collision.
        for mode, package in PACKAGES.items():
            positions[mode] = visual.views(output/f'{scene}-{mode}', scene, cameras, package)
            print(f'{scene} {mode} native 1080p view set passed', flush=True)
        evidence[scene] = {'positions': positions, 'image_metrics': image_metrics(output, scene, positions)}
    west.write_json(output/'comparison.json', evidence)


def motion(output):
    stored = west.read_json(previous_qa.OUTPUT/'reopen.json')['results']
    reports = {}
    regions = {
        'central': [[.10,.64],[.41,.50],[.67,.30],[.80,.43],[.69,.63],[.50,.91],[.19,.99],[.10,.99]],
        'northwest': previous_qa.REGIONS['reported'],
    }
    shoreline.REGIONS.update(regions)
    for scene in stage.SCENES:
        positions = {'central': (216., -17., 1.84631, 98., -14.),
                     'northwest': stored[scene]['poses']['reported']}
        for name, pos in positions.items():
            view = f'{name}-{scene}'
            shoreline.POSES[view] = (scene, *pos)
            checks, native_views = {}, {}
            for mode, package in PACKAGES.items():
                target = output/f'{view}-{mode}'
                run = shoreline.capture(view, package, target)
                native_views[mode] = run['frames'][0]['pose']
                checks[mode] = shoreline.analyze(view, target, run)
                if checks[mode]['frame_count'] != 60 or checks[mode]['seconds'] < 14.5:
                    raise RuntimeError(f'The live shoreline control is incomplete at {view}/{mode}')
                print(f'{view} {mode} shoreline motion captured', flush=True)
            if max(abs(a-b) for a,b in zip(*native_views.values())) > .02:
                raise RuntimeError(f'Matched shoreline camera moved at {view}')
            reports[view] = checks
    west.write_json(output/'series.json',reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'views', 'motion', 'engine-walk', 'dimensions'))
    parser.add_argument('--run',default='radeon')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    if args.action == 'prepare':
        prepare()
        return
    identity()
    output = OUTPUT/f'{args.action}-{args.run}'
    output.mkdir()
    if args.action == 'views':
        views(output)
    elif args.action == 'motion':
        motion(output)
    elif args.action == 'dimensions':
        native.renderer_dimensions(PACKAGES['candidate'], output/'candidate')
    else:
        with patch.object(engine, 'PACKAGES', PACKAGES):
            engine.engine_walk(output)


if __name__ == '__main__':
    main()
