"""Investigate the hard blue edge west of the saved northwest shore closure."""

import argparse
import re
import shutil
from unittest.mock import patch

import check_m01_packaged_trade_clouds as saved
import check_m01_atmosphere_depth as atmosphere
import diagnose_m01_northwest_black_shore as northwest
from check_m01_pale_carbonate_sand import fixed_camera
from diagnose_m01_e462_pale_strip import hide, hide_water
from diagnose_m01_west_water_zone import frame, set_wave, snapshot_zone


ROOT, west = saved.ROOT, saved.WEST
SOURCE = saved.stage.TARGET
TARGET = ROOT / '.local/FallRecoveryTrialM01WestBedEdge'
REPORT = ROOT / 'reports/local/m01-west-bed-edge'
EDITOR = northwest.offshore.corner.surf.central.root.reduced.density.motion.Editor
corner = northwest.offshore.corner
TRIAL_ACTOR = 'M01 West Bed Edge Render Probe'
POSES = {'west-end': (-477., 283., 2.5634922981, 23., -13.),
         'west-off-axis': (-477., 283., 2.5634922981, 352., -13.),
         'middle-control': (-429., 262., 3.1554067135, 26., -12.)}
PIXELS = [(x, y) for x in (.085,.12,.15,.18,.22,.25,.29,.31,.33,.35,.37,.39,.44,.50)
          for y in (.412,.432,.452,.472,.492,.512,.532,.552,.572)]


def inventory(root):
    return saved.stage.mainland.popoia.inventory(root)


def guard():
    saved.stage.guard(True)
    saved.identity()
    clone = west.read_json(REPORT / 'clone.json')
    if any(inventory(path) != clone['assets'] for path in (SOURCE, TARGET)):
        raise RuntimeError('The verified source or disposable asset files changed')
    return clone


def clone():
    if TARGET.exists() or (REPORT / 'clone.json').exists():
        raise RuntimeError('The isolated west bed check already exists')
    saved.stage.guard(True)
    saved.identity()
    TARGET.mkdir()
    REPORT.mkdir(exist_ok=True)
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for name in ('Config', 'Build', 'Content', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / name, TARGET / name, ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    west.write_json(REPORT / 'clone.json', dict(source=str(SOURCE), target=str(TARGET), assets=inventory(SOURCE)))
    guard()


def baseline(output):
    saved.identity()
    results = {}
    for scene in saved.stage.SCENES:
        results[scene] = saved.visual.views(output / scene, scene, POSES, saved.PAC['candidate'])
        print(scene, 'Trade Clouds Development rendered current west shoreline at 1080p', flush=True)
    west.write_json(output / 'views.json', results)


def controls(output, port):
    guard()
    editor = EDITOR(TARGET / 'Sanctuary.uproject', port)
    results = {}
    try:
        for scene in saved.stage.SCENES:
            corner.ready(lambda: saved.stage.ROUTE.load(editor, scene))
            with corner.play_current(editor):
                e, n, feet, heading, pitch = POSES['west-end']
                fixed_camera(editor, dict(E=e, N=n, feet=feet, grid_heading_deg=heading), pitch)
                view = (scene, e, n, heading, pitch)
                before = snapshot_zone(editor, output / f'{scene}-water-before.json')
                captures = {f'baseline-{phase}': frame(editor, output, f'{scene}-baseline-{phase}', view, float(phase))
                            for phase in (7, 20, 33)}
                with patch.multiple(corner, PIXELS=PIXELS, PROFILE=[]):
                    corner.trace(editor, output / f'{scene}-rays.json')
                with hide_water(editor), hide(editor, northwest.offshore.LEGACY):
                    captures['without-water'] = frame(editor, output, f'{scene}-without-water', view, 20.)
                with hide(editor, northwest.offshore.BED):
                    captures['without-existing-bed'] = frame(editor, output, f'{scene}-without-existing-bed', view, 20.)
                with northwest.sun_shadow_off(editor):
                    captures['without-sun-shadows'] = frame(editor, output, f'{scene}-without-sun-shadows', view, 20.)
                captures['restored'] = frame(editor, output, f'{scene}-restored', view, 20.)
                if snapshot_zone(editor, output / f'{scene}-water-after.json') != before:
                    raise RuntimeError('An unsaved control changed the water zone')
                pose = captures['baseline-20']['snapshot']['camera']
                if any(max(abs(a - b) for a, b in zip(pose, row['snapshot']['camera'])) > .004 for row in captures.values()):
                    raise RuntimeError('A controlled capture moved its camera')
                results[scene] = captures
                print(scene, 'matched wave/bed/light controls and native rays completed', flush=True)
    finally:
        guard()
    west.write_json(output / 'complete.json', dict(editor=editor.identity, captures=results))


def trial_actor(editor, variant, remove=False):
    work = REPORT / f'trial-bed-{variant}'
    if not remove:
        audit = west.read_json(work / 'audit.json')
        exported = west.read_json(work / 'export.json')
        if (saved.digest(work / 'west_bed.fbx') != exported['fbx_sha256']
                or audit['obj_sha256'] != exported['obj_sha256']
                or audit['minimum_wave_trough_clearance_m'] < .45 or audit['retained_overlap_m2'] > 1e-5):
            raise RuntimeError('The guarded source mesh or export changed')
    command = f'''
from pathlib import Path
import unreal
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
found=[actor for actor in actors.get_all_level_actors() if actor.get_actor_label()=={TRIAL_ACTOR!r}]
'''
    if remove:
        corner.ready(lambda: editor.python(command + '''
for actor in found:
    assert actors.destroy_actor(actor)
'''))
        return
    corner.ready(lambda: editor.python(command + f'''
assert not found
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
base,=[actor.static_mesh_component for actor in actors.get_all_level_actors() if actor.get_actor_label()=={northwest.offshore.BED!r}]
assert base.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION
folder='/Game/GeneratedLocal/M01WestBedEdgeQA'
asset={('WestBed' if variant == '20cm' else 'WestBedShoreward')!r}
path=folder+'/'+asset
mesh=assets.load_asset(path) if assets.does_asset_exist(path) else None
if not mesh:
    task=unreal.AssetImportTask()
    task.filename={str(work / 'west_bed.fbx')!r}
    task.destination_path=folder
    task.destination_name=asset
    task.automated=True
    task.save=False
    options=unreal.FbxImportUI()
    options.import_materials=False
    options.import_textures=False
    options.static_mesh_import_data.auto_generate_collision=False
    options.static_mesh_import_data.build_nanite=False
    options.static_mesh_import_data.normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options=options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=assets.load_asset(path)
assert mesh
new=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0.,0.,0.),unreal.Rotator())
new.set_actor_label({TRIAL_ACTOR!r})
c=new.static_mesh_component
c.set_static_mesh(mesh)
c.set_material(0,base.get_material(0))
c.set_cast_shadow(base.get_editor_property('cast_shadow'))
c.set_collision_profile_name('NoCollision')
c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
new.set_actor_enable_collision(False)
assert c.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION and not new.get_actor_enable_collision()
'''))


def comparison(output, port, variant, matched):
    guard()
    editor = EDITOR(TARGET / 'Sanctuary.uproject', port)
    corridor = saved.stage.ROUTE.probe_plan()
    ground_points = corridor + [(e, n) for e in range(-493, -439, 2) for n in range(282, 310, 2)]
    results = {}
    prior = west.read_json(REPORT / f'trial-{matched}/complete.json') if matched else None
    if prior and prior['editor'] != editor.identity:
        raise RuntimeError('The comparison must reuse the exact earlier baseline editor instance')
    try:
        for scene in saved.stage.SCENES:
            corner.ready(lambda: saved.stage.ROUTE.load(editor, scene))
            paired = {'baseline': prior['controls'][scene]['baseline']} if prior else {}
            for mode in (('trial',) if prior else ('baseline', 'trial')):
                if mode == 'trial':
                    trial_actor(editor, variant)
                try:
                    with corner.play_current(editor):
                        tag = f'{scene}-{mode}'
                        zone = snapshot_zone(editor, output / f'{tag}-water.json')
                        ground = output / f'{tag}-collision.json'
                        corner.collision_traces(editor, ground, ground_points)
                        cases = {}
                        for site, (e, n, feet, heading, pitch) in POSES.items():
                            fixed_camera(editor, dict(E=e, N=n, feet=feet, grid_heading_deg=heading), pitch)
                            view = (scene, e, n, heading, pitch)
                            for phase in ((7, 20, 33) if site == 'west-end' else (20,)):
                                name = f'{site}-{phase}'
                                cases[name] = frame(editor, output, f'{tag}-{name}', view, float(phase))
                        fixed_gpu = None
                        if scene == 'day':
                            e, n, feet, heading, pitch = POSES['west-end']
                            fixed_camera(editor, dict(E=e, N=n, feet=feet, grid_heading_deg=heading), pitch)
                            set_wave(editor, -1.)
                            with patch.object(atmosphere.profiler, 'TARGET', TARGET):
                                fixed_gpu = atmosphere.profiler.profile_csv(editor, output, f'M01WestEdge-{output.name}-{mode}')
                        paired[mode] = dict(zone=zone, collision=west.read_json(ground), render=cases, engine=fixed_gpu)
                finally:
                    if mode == 'trial':
                        trial_actor(editor, variant, remove=True)
            first, second = paired['baseline'], paired['trial']
            if first['collision'] != second['collision'] or first['zone'] != second['zone']:
                raise RuntimeError('The render-only bed changed local collision, route, or water settings')
            for site, one in first['render'].items():
                a, b = one['snapshot']['camera'], second['render'][site]['snapshot']['camera']
                if max(abs(x - y) for x, y in zip(a, b)) > .004:
                    raise RuntimeError(f'The tested camera moved between renders: {site}')
            results[scene] = paired
            print(scene, f'five paired views and {len(ground_points)} unchanged height/normal/collision probes', flush=True)
    finally:
        guard()
    west.write_json(output / 'complete.json', dict(editor=editor.identity, controls=results, baseline_run=matched,
                    route_probes=len(corridor),
                    local_probes=len(ground_points) - len(corridor)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('clone', 'baseline', 'controls', 'trial'))
    parser.add_argument('--run', default='radeon')
    parser.add_argument('--port', type=int, default=8033)
    parser.add_argument('--variant', choices=('20cm', 'pockets-shoreward'), default='20cm')
    parser.add_argument('--matched')
    args = parser.parse_args()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', name) for name in (args.run, args.matched or args.run)):
        parser.error('Choose a fresh simple run label')
    if args.action == 'clone':
        clone()
    else:
        output = REPORT / f'{args.action}-{args.run}'
        output.mkdir(parents=True)
        if args.action == 'baseline':
            baseline(output)
        elif args.action == 'controls':
            controls(output, args.port)
        else:
            comparison(output, args.port, args.variant, args.matched)
