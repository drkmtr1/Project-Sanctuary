"""Save and independently reopen only the softer mainland canopy treatment."""

import argparse
import shutil
from pathlib import Path

import check_m01_mainland_cover as trial
import stage_m01_popoia_scrub_candidate as popoia


ROOT, SOURCE = popoia.ROOT, popoia.TARGET
NAME = 'FallRecoveryTrialM01MainlandCoverSoft'
TARGET = ROOT / '.local' / NAME
BACKUP = ROOT / '.local/backups/m01-mainland-cover-soft-before'
REPORT = ROOT / 'reports/local/m01-mainland-cover-saved'
REOPENED = popoia.REPORT / 'reopened'
SAVED_FOLDER = Path('Content/GeneratedLocal/M01MainlandCoverQA')
ASSETS = [SAVED_FOLDER / f'{name}.uasset' for name in ('M_MainlandCoverTrial', 'T_MainlandCanopyGuide')]
SOFT_SCALE = .77
ORIGINAL = '/Game/GeneratedLocal/M01ShoreTransitionQA/M_ParkLawn_CentralShore.M_ParkLawn_CentralShore'
MATERIAL = '/Game/GeneratedLocal/M01MainlandCoverQA/M_MainlandCoverTrial.M_MainlandCoverTrial'
SCENES = ('day', 'morning')
VIEWS = {**popoia.VIEW_SITES, 'close-ribbon': (311.4, -79.4, 121., .8)}
WEST, ROUTE, READY, digest = popoia.west, popoia.route, popoia.ready, popoia.digest


def source_identity():
    popoia.guard(True)
    reopened = WEST.read_json(popoia.REPORT / 'reopen.json')
    maps = WEST.hashes(SOURCE)
    if maps != reopened['maps']:
        raise RuntimeError('The Popoiʻa maps differ from the verified saved candidate')
    prior = ROOT / '.local/NWShoreShipping-release'
    if any(digest(SOURCE / name) != checksum for name, checksum in reopened['assets'].items()):
        raise RuntimeError('A verified island material or mesh differs')
    return {'maps': maps, 'files': popoia.inventory(SOURCE), 'exe': digest(SOURCE / popoia.DEV_GAME),
            'shipping_maps': WEST.hashes(prior)}


def require_trial():
    guide = WEST.read_json(trial.GUIDE)
    strong_path = trial.REPORT / 'matched-cover/complete.json'
    soft_path = trial.REPORT / 'soft-cover/complete.json'
    comparison = trial.REPORT / 'closer-cover/closer-measures.json'
    mask = trial.GUIDE.with_name('mainland_canopy.png')
    strong = WEST.read_json(strong_path)
    softer = WEST.read_json(soft_path)
    measurements = WEST.read_json(comparison)
    if (guide['mask_sha256'] != digest(mask) or not guide['zero_outer_edge_verified']
            or guide['nonzero_pixels_outside_valid_supported_dry_neighborhood']
            or guide['nonzero_pixels_by_canopy_class']['255'] or guide['matched_weak_height_blend_points'] < 3
            or not strong['saved_assets_unchanged']):
        raise RuntimeError('The exact source-supported canopy guide and validated trial are required')
    for scene in SCENES:
        trial.compare_capture(softer[scene]['baseline'], softer[scene]['cover'], scene)
        shade = measurements['scenes'][scene]['darkened_after_trial']
        if not (shade['normal_delta_median'] < shade['softer_delta_median'] < -8.):
            raise RuntimeError('Expected measured softer shading in both pilot light conditions')
    return {str(path.relative_to(ROOT)): digest(path)
            for path in (trial.GUIDE, mask, strong_path, soft_path, comparison)}


def clone():
    if any(path.exists() for path in (TARGET, BACKUP, REPORT)):
        raise FileExistsError('Use the fresh mainland package clone, report and backup folders')
    source = source_identity()
    trial_proof = require_trial()
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Build', 'Config', 'Content', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for relative in ROUTE.MAPS.values():
        backup = BACKUP / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / relative, backup)
    REPORT.mkdir()
    WEST.write_json(REPORT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), backup=str(BACKUP),
                   source_identity=source, trial=trial_proof, scale=SOFT_SCALE))
    guard(False)


def guard(saved):
    receipt = WEST.read_json(REPORT / 'clone.json')
    source = receipt['source_identity']
    candidate = popoia.inventory(TARGET)
    if saved:
        for asset in ASSETS:
            if candidate.pop(asset.as_posix(), None) is None:
                raise RuntimeError(f'Missing saved softer graph or source guide: {asset}')
        for scene, relative in ROUTE.MAPS.items():
            if candidate[relative.as_posix()] == source['maps'][scene]:
                raise RuntimeError(f'The {scene} copy did not retain the softer assignment')
            candidate[relative.as_posix()] = source['maps'][scene]
    if (receipt['source'] != str(SOURCE) or receipt['target'] != str(TARGET) or receipt['backup'] != str(BACKUP)
            or receipt['trial'] != require_trial() or receipt['scale'] != SOFT_SCALE
            or source_identity() != source or WEST.hashes(BACKUP) != source['maps']
            or candidate != source['files'] or digest(TARGET / popoia.DEV_GAME) != source['exe']):
        raise RuntimeError('A source, saved protected asset, original backup or native binary changed')
    return receipt


def record_slots(editor, path):
    READY(lambda: editor.python(f'''
import json,unreal
inventory=unreal._m01_mainland_tools['slot_inventory'](
    unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors())
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump({{label:[item.get_path_name() if item else None for item in materials]
               for label,(_,_,materials) in inventory.items()}},stream,indent=2,sort_keys=True)
'''))
    return WEST.read_json(path)


def load_trial(editor):
    # Reuse the reviewed experiment graph builder with this exact saved-clone path.
    READY(lambda: editor.python(f'''
import runpy,unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
unreal._m01_mainland_tools=runpy.run_path({str(trial.SCRIPT)!r})
trial_globals=unreal._m01_mainland_tools['guard'].__globals__
assert trial_globals['PROJECT']==Path({str(trial.TARGET)!r})
trial_globals['PROJECT']=Path({str(TARGET)!r})
'''))


def verify_graph(editor, path):
    READY(lambda: editor.python(f'''
import json,unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
graph=assets.load_asset({MATERIAL!r})
nodes=unreal.MaterialEditingLibrary.get_material_expressions(graph)
envelope,=[n for n in nodes if isinstance(n,unreal.MaterialExpressionCustom)
           and 'Weight * smoothstep(' in n.get_editor_property('code')]
code=envelope.get_editor_property('code')
assert code.strip()=='return 0.77 * Weight * smoothstep(255.0, 425.0, Position.z);',code
guide,=[n.get_editor_property('texture') for n in nodes if isinstance(n,unreal.MaterialExpressionTextureSample)
        and n.get_editor_property('texture') and n.get_editor_property('texture').get_name()=='T_MainlandCanopyGuide']
assert not guide.get_editor_property('srgb') and guide.get_editor_property('address_x')==unreal.TextureAddress.TA_CLAMP
assert guide.get_editor_property('address_y')==unreal.TextureAddress.TA_CLAMP
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(path=graph.get_path_name(),guide=guide.get_path_name(),envelope=code),stream,indent=2)
'''))
    return WEST.read_json(path)


def install(port):
    guard(False)
    editor = trial.optics.Editor(TARGET / 'Sanctuary.uproject', port)
    READY(lambda: ROUTE.load(editor, 'day'))
    load_trial(editor)
    trial.native(editor, 'configure', str(trial.GUIDE), str(REPORT / 'graph-created.json'))
    trial.native(editor, 'set_weight', SOFT_SCALE)
    graph = verify_graph(editor, REPORT / 'soft-graph.json')
    READY(lambda: editor.python(f'''
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
for name in ({graph['path']!r},{graph['guide']!r}):
    asset=assets.load_asset(name)
    assert asset and assets.save_loaded_asset(asset,False),name
'''))
    for scene in SCENES:
        if scene != 'day':
            READY(lambda: ROUTE.load(editor, scene))
        before = record_slots(editor, REPORT / f'{scene}-original-slots.json')
        trial.native(editor, 'assign', True, str(REPORT / f'{scene}-modified-slots.json'))
        actual = record_slots(editor, REPORT / f'{scene}-candidate-slots.json')
        wanted = {label: [MATERIAL if name == ORIGINAL else name for name in slots] for label, slots in before.items()}
        audited = WEST.read_json(trial.REPORT / f'matched-cover/{scene}-cover-1-slots.json')
        if wanted != actual or WEST.read_json(REPORT / f'{scene}-modified-slots.json') != audited:
            raise RuntimeError(f'The saved change must match only the reviewed {scene} terrain material receivers')
        READY(lambda: editor.python(f'''
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert world.get_path_name().startswith({ROUTE.LEVELS[scene]!r}+'.')
assert not levels.is_in_play_in_editor() and levels.save_current_level()
del unreal._m01_mainland_restore
'''))
        print(f'{scene} softer material saved', flush=True)
    guard(True)
    WEST.write_json(REPORT / 'install.json', dict(editor=editor.identity, maps=WEST.hashes(TARGET), graph=graph,
                   assets={name.as_posix(): digest(TARGET / name) for name in ASSETS}))


def verify(port):
    guard(True)
    installed = WEST.read_json(REPORT / 'install.json')
    editor = trial.optics.Editor(TARGET / 'Sanctuary.uproject', port)
    if (editor.identity['processId'] == installed['editor']['processId'] or WEST.hashes(TARGET) != installed['maps']
            or any(digest(TARGET / name) != sha for name, sha in installed['assets'].items())):
        raise RuntimeError('Use a new editor process and the exact saved files')
    output = REPORT / 'reopened'
    output.mkdir()
    load_trial(editor)
    if verify_graph(editor, output / 'graph.json') != installed['graph']:
        raise RuntimeError('The verified softer response failed to reopen')
    results = {}
    for scene in SCENES:
        READY(lambda: ROUTE.load(editor, scene))
        for stem, actual in (
            ('scene', READY(lambda: ROUTE.snapshot(editor, scene, output / f'{scene}-scene.json'))),
            ('exposure', popoia.opens(editor, output / f'{scene}-exposure.json')),
            ('geometry', popoia.stored_geometry(editor, output / f'{scene}-geometry.json')),
        ):
            if actual != WEST.read_json(REOPENED / f'{scene}-{stem}.json'):
                raise RuntimeError(f'Saved {stem} changed in {scene}')
        if record_slots(editor, output / f'{scene}-slots.json') != WEST.read_json(REPORT / f'{scene}-candidate-slots.json'):
            raise RuntimeError(f'The saved mainland assignment failed to reopen in {scene}')
        with trial.optics.play_current(editor):
            water = trial.optics.snapshot_zone(editor, output / f'{scene}-water.json')
            if water != WEST.read_json(REOPENED / f'{scene}-water.json'):
                raise RuntimeError(f'Ocean settings or waves changed in {scene}')
            counts = {}
            for name, points in (('route', ROUTE.probe_plan()), ('island', popoia.trial.base.ISLAND_PROBES)):
                path = output / f'{scene}-{name}-traces.json'
                trial.optics.collision_traces(editor, path, points)
                before, after = [WEST.read_json(folder / path.name) for folder in (REOPENED, output)]
                if before != after:
                    raise RuntimeError(f'The native {name} collision originals differ in {scene}')
                counts[name] = len(after['vertical'])
            path = output / f'{scene}-view-ground.json'
            trial.optics.collision_traces(editor, path, [site[:2] for site in VIEWS.values()])
            views = {}
            for (name, (east, north, heading, pitch)), hit in zip(VIEWS.items(), WEST.read_json(path)['vertical']):
                if not hit or hit['xyz'][2] < 1. or hit['normal_xyz'][2] < .72:
                    raise RuntimeError(f'Expected verified dry, usable camera ground for {scene}/{name}')
                views[name] = (east, north, hit['xyz'][2], heading, pitch)
        results[scene] = {'exact_collision_probes': counts, 'views': views, 'exact_scene_geometry': True,
                          'exact_water': True, 'exact_exposure': True, 'exact_material_slots': True}
        print(f'{scene} reopened with the exact island, land, water and collision', flush=True)
    guard(True)
    WEST.write_json(REPORT / 'reopen.json', dict(editor=editor.identity, maps=installed['maps'],
                   assets=installed['assets'], scale=SOFT_SCALE, results=results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'install', 'verify'))
    parser.add_argument('--port', type=int, default=8030)
    args = parser.parse_args()
    if args.action == 'clone':
        clone()
    else:
        {'install': install, 'verify': verify}[args.action](args.port)


if __name__ == '__main__':
    main()
