"""Save and independently reopen the verified Popoiʻa variant in a separate project."""

import argparse
import shutil
from pathlib import Path

import check_m01_popoia_scrub as trial
import stage_m01_northwest_shoreline as previous


ROOT = previous.ROOT
NAME = 'FallRecoveryTrialM01PopoiaScrub'
SOURCE = ROOT / '.local/NWShoreShipping-release'
DEV = previous.TARGET
TARGET = ROOT / '.local' / NAME
BACKUP = ROOT / '.local/backups/m01-popoia-scrub-before'
REPORT = ROOT / 'reports/local/m01-popoia-scrub-saved'
SHIPPING = ROOT / 'reports/local/m01-northwest-shipping/release/build.json'
TRIAL_RECEIPT = trial.REPORT / 'matched-controls/complete.json'
FOLDER = Path('Content/GeneratedLocal/M01PopoiaScrubQA')
ASSETS = [FOLDER / name for name in ('SM_PopoiaScrubTrial.uasset', 'M_PopoiaScrubApprox.uasset',
                                     'T_PopoiaScrubFeather.uasset')]
DEV_GAME = Path('Binaries/Win64/Sanctuary.exe')
PROTECTED = ('Sanctuary.uproject',
             'Plugins/SanctuaryFallRecovery/Binaries/Win64/UnrealEditor-SanctuaryFallRecovery.dll')
route, west, digest, ready = previous.route, previous.west, previous.digest, previous.ready
inventory, opens = previous.central.files, previous.central.read_exposure
SCENES = ('day', 'morning')
VIEW_SITES = {
    'spawn': (190., 0., 90., 0.),
    'popoia': (190., 0., 56.88, 0.),
    'west-bank': (50.436, 96.022, 70.875, -3.),
    'central-shore': (205.2, -17.2, 98., -14.),
    'northwest-shore': (-389., 260., 325., -13.),
}


def source_data():
    shipping = west.read_json(SHIPPING)
    shipping_game = Path(shipping['game'])
    if (Path(shipping['project']).parent != SOURCE or Path(shipping['source']) != DEV
            or digest(shipping_game) != shipping['game_sha256']):
        raise RuntimeError('The verified Northwest Shipping source or executable differs')
    maps = shipping['source_and_staged_maps']
    files = inventory(SOURCE)
    if (west.hashes(SOURCE) != maps or west.hashes(DEV) != maps or files != inventory(DEV)
            or any(digest(SOURCE / relative) != digest(DEV / relative) for relative in PROTECTED)):
        raise RuntimeError('The Shipping and Development inputs must have identical maps, content, config and editor code')
    return maps, files


def trial_data(maps):
    proof = west.read_json(TRIAL_RECEIPT)
    mask = west.read_json(trial.MASK)
    png = trial.MASK.with_name('popoia_scrub_feather.png')
    source_audit = west.read_json(trial.base.REPORT / 'source-audit-with-canopy.json')
    canopy = ROOT / source_audit['canopy']['file']
    reference = trial.base.REPORT / 'starr-2005-popoia-reference.jpg'
    geometry = proof['geometry']
    if (not proof['disk_verified'] or geometry['scrub_faces'] != 400 or geometry['rock_faces'] != 86
            or not geometry['scrub_face_support_verified'] or geometry['mask_sha256'] != digest(png)
            or digest(canopy) != mask['source_mask_sha256'] or digest(ROOT / source_audit['coarse_source'])
            != mask['source_component_sha256'] or mask['pixels_outside_selected_component_with_nonzero_weight']
            or mask['pixels_inside_zero_band_with_nonzero_weight']
            or west.read_json(trial.REPORT / 'preservation.json')['saved_map_hashes'] != maps):
        raise RuntimeError('The bounded scrub trial, source landcover or approved surface mask differs')
    if digest(reference) != '3069123dcbdc6cb6052fb691ebb9e60c2da0e98d4eb32ed0b736c8edc57f7570':
        raise RuntimeError('Expected the independently credited and reviewed reference photo')
    return {'native_trial': digest(TRIAL_RECEIPT), 'canopy_window': digest(canopy), 'mask': digest(png),
            'mask_receipt': digest(trial.MASK), 'photo': digest(reference)}


def stage():
    original, files = source_data()
    inputs = trial_data(original)
    if any(path.exists() for path in (TARGET, BACKUP, REPORT)):
        raise RuntimeError('Use fresh project, backup and report paths')
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Build', 'Config', 'Content'):
        shutil.copytree(SOURCE / folder, TARGET / folder)
    for folder in ('Plugins', 'Binaries'):
        shutil.copytree(DEV / folder, TARGET / folder, ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    for relative in route.MAPS.values():
        backup = BACKUP / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / relative, backup)
    if inventory(TARGET) != files or west.hashes(BACKUP) != original:
        raise RuntimeError('The isolated Shipping-derived project or exact backup differs')
    REPORT.mkdir()
    west.write_json(REPORT / 'clone.json', dict(source=str(SOURCE), development_binary_source=str(DEV),
                   target=str(TARGET), backup=str(BACKUP), original=original, files=files, inputs=inputs,
                   dev_binary=digest(DEV / DEV_GAME)))


def guard(saved):
    receipt = west.read_json(REPORT / 'clone.json')
    original, files = source_data()
    candidate = inventory(TARGET)
    if saved:
        for asset in ASSETS:
            if candidate.pop(asset.as_posix(), None) is None:
                raise RuntimeError(f'Missing saved trial asset: {asset}')
        for scene, relative in route.MAPS.items():
            if candidate[relative.as_posix()] == original[scene]:
                raise RuntimeError(f'The {scene} map has no saved material treatment')
            candidate[relative.as_posix()] = original[scene]
    if (receipt['source'] != str(SOURCE) or receipt['target'] != str(TARGET)
            or receipt['backup'] != str(BACKUP) or west.hashes(BACKUP) != original
            or receipt['original'] != original or receipt['files'] != files or candidate != files
            or digest(TARGET / DEV_GAME) != receipt['dev_binary'] or trial_data(original) != receipt['inputs']):
        raise RuntimeError('A protected asset, source identity, transfer or backup changed')
    return receipt


def install(port):
    guard(False)
    editor = trial.optics.Editor(TARGET / 'Sanctuary.uproject', port)
    ready(lambda: route.load(editor, 'day'))
    ready(lambda: editor.python(f"import runpy; unreal._m01_popoia_tools=runpy.run_path({str(trial.base.SCRIPT)!r}); "
                                f"unreal._m01_popoia_scrub_tools=runpy.run_path({str(trial.SCRIPT)!r})"))
    trial.base.script(editor, 'configure', str(trial.base.SOURCE_AUDIT), str(REPORT / 'rock-geometry.json'))
    trial.native(editor, 'configure', str(trial.MASK), str(REPORT / 'scrub-geometry.json'))
    geometry = west.read_json(REPORT / 'scrub-geometry.json')
    if geometry != west.read_json(TRIAL_RECEIPT)['geometry']:
        raise RuntimeError('The separate build preparation did not reproduce the reviewed geometry and material')
    ready(lambda: editor.python(f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
editor_assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
for name in ('SM_PopoiaScrubTrial','M_PopoiaScrubApprox','T_PopoiaScrubFeather'):
    asset=editor_assets.load_asset('/Game/GeneratedLocal/M01PopoiaScrubQA/'+name)
    assert asset and editor_assets.save_loaded_asset(asset,False),name
'''))
    for scene in SCENES:
        if scene != 'day':
            ready(lambda: route.load(editor, scene))
        trial.native(editor, 'visible_variant', 'scrub')
        ready(lambda: editor.python(f'''
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert world.get_path_name().startswith({route.LEVELS[scene]!r}+'.')
assert not levels.is_in_play_in_editor()
assert levels.save_current_level()
'''))
        print(f'{scene} saved with original collision and separate scrub render sections', flush=True)
    guard(True)
    west.write_json(REPORT / 'install.json', dict(editor=editor.identity, maps=west.hashes(TARGET),
                   assets={asset.as_posix(): digest(TARGET / asset) for asset in ASSETS}, geometry=geometry))


def stored_geometry(editor, path):
    ready(lambda: editor.python(f'''
import json, runpy, unreal
q=runpy.run_path({str(trial.base.SCRIPT)!r})
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
original,=[a for a in actors if a.get_actor_label()==q['LABEL']]
visual,=[a for a in actors if a.get_actor_label()==q['MARK']]
oc,vc=original.static_mesh_component,visual.static_mesh_component
assert original.get_actor_enable_collision() and original.get_editor_property('hidden')
assert not visual.get_actor_enable_collision() and not visual.get_editor_property('hidden')
assert vc.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION
assert oc.get_collision_enabled()==unreal.CollisionEnabled.QUERY_AND_PHYSICS
assert oc.static_mesh.get_path_name()==q['SOURCE']
assert vc.static_mesh.get_path_name().split('.')[0]=='/Game/GeneratedLocal/M01PopoiaScrubQA/SM_PopoiaScrubTrial'
assert oc.get_material(0)==vc.get_material(0)
assert vc.get_material(1).get_path_name()==q['ROCK']
assert vc.get_material(2).get_path_name().split('.')[0]=='/Game/GeneratedLocal/M01PopoiaScrubQA/M_PopoiaScrubApprox'
assert oc.get_world_location()==vc.get_world_location() and oc.get_world_scale()==vc.get_world_scale()
assert oc.get_world_rotation()==vc.get_world_rotation()
mesh=q['mesh_data'](vc.static_mesh)
triangles=q['triangle_signatures'](mesh)
_,material_ids,has_ids=q['MATERIALS'].get_all_triangle_material_i_ds(mesh)
ids=list(q['LIST'].convert_index_list_to_array(material_ids))
assert has_ids and len(ids)==len(triangles)
with open({str(trial.MASK)!r},encoding='utf-8') as stream:
    eligibility=json.load(stream)
def key(face):
    return tuple(sorted(tuple(round(component/10) for component in v) for v in face))
expected={{key(face) for face in eligibility['scrub_face_signatures_ue_cm_0_01']}}
assert len(expected)==ids.count(2) and {{key(t) for t,i in zip(triangles,ids) if i==2}}==expected
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(mesh_digest=q['digest'](triangles),island_digest=q['digest']([t for t,i in zip(triangles,ids) if i in [1,2]]),
                   scrub_faces=ids.count(2),rock_faces=ids.count(1),total_faces=len(triangles),
                   scrub_faces_digest=q['digest']([t for t,i in zip(triangles,ids) if i==2])),stream,indent=2)
'''))
    return west.read_json(path)


def verify(port):
    guard(True)
    installed = west.read_json(REPORT / 'install.json')
    editor = trial.optics.Editor(TARGET / 'Sanctuary.uproject', port)
    if (installed['editor']['processId'] == editor.identity['processId'] or installed['maps'] != west.hashes(TARGET)
            or any(digest(TARGET / name) != checksum for name, checksum in installed['assets'].items())):
        raise RuntimeError('Reopen the exact saved isolated project in a new editor process')
    output = REPORT / 'reopened'
    output.mkdir()
    reference = west.read_json(TRIAL_RECEIPT)['results']
    evidence = {}
    for scene in SCENES:
        ready(lambda: route.load(editor, scene))
        source_inventory = west.read_json(previous.OUTPUT / 'reopened' / f'{scene}-scene.json')
        actual = ready(lambda: route.snapshot(editor, scene, output / f'{scene}-scene.json'))
        actual['meshes'] = [row for row in actual['meshes'] if row['label'] != 'M01 Popoia material-only render trial']
        if actual != source_inventory:
            raise RuntimeError(f'Unexpected change to the existing {scene} scene inventory')
        if opens(editor, output / f'{scene}-exposure.json') != west.read_json(previous.OUTPUT / 'reopened' / f'{scene}-volume.json'):
            raise RuntimeError(f'Exposure settings changed in {scene}')
        geometry = stored_geometry(editor, output / f'{scene}-geometry.json')
        if any(geometry[key] != installed['geometry'][key] for key in (
                'mesh_digest', 'island_digest', 'scrub_faces', 'rock_faces', 'total_faces')):
            raise RuntimeError(f'The saved geometry or sections differed in {scene}')
        original = reference[scene]['runs']['original'][0]
        with trial.optics.play_current(editor):
            trial.verify_render_variant(editor, 'scrub', installed['geometry'])
            for name, plan, key in (('route', route.probe_plan(), 'route'),
                                    ('island', trial.base.ISLAND_PROBES, 'island_traces')):
                target = output / f'{scene}-{name}-traces.json'
                trial.optics.collision_traces(editor, target, plan)
                if west.read_json(target) != original[key]:
                    raise RuntimeError(f'A native {scene} {name} trace differs from the verified original')
            water = trial.optics.snapshot_zone(editor, output / f'{scene}-water.json')
            if any(water[key] != original['water'][key] for key in water if key != 'wave_asset'):
                raise RuntimeError(f'Water/wave overlay changed in {scene}')
            frames = output / f'{scene}-view-ground.json'
            trial.optics.collision_traces(editor, frames, [site[:2] for site in VIEW_SITES.values()])
            ground = west.read_json(frames)['vertical']
            views = {}
            for (name, (e,n,heading,pitch)), hit in zip(VIEW_SITES.items(), ground):
                if hit is None or hit['xyz'][2] <= .92125 or hit['normal_xyz'][2] < .72:
                    raise RuntimeError(f'The packaged {scene}/{name} camera requires verified walkable ground')
                views[name] = (e, n, hit['xyz'][2], heading, pitch)
        evidence[scene] = {'geometry': geometry, 'route_probes_exact': len(original['route']['vertical']),
                           'island_probes_exact': len(original['island_traces']['vertical']),
                           'wave_settings_equal': True, 'route_collision_equal': True, 'views': views}
        print(f'{scene} reopened with exact mesh and native collision', flush=True)
    guard(True)
    west.write_json(REPORT / 'reopen.json', dict(editor=editor.identity, maps=installed['maps'],
                   assets=installed['assets'],results=evidence, rights='Local development only; C-CAP redistribution review remains open.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'install', 'verify'))
    parser.add_argument('--port', type=int, default=8028)
    args = parser.parse_args()
    if args.action == 'clone':
        stage()
    elif args.action == 'install':
        install(args.port)
    else:
        verify(args.port)


if __name__ == '__main__':
    main()
