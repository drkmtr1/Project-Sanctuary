"""Compare original, rock, and C-CAP scrub Popoiʻa render sections in native Unreal."""

import argparse
import re
from unittest.mock import patch

import check_m01_popoia_material as base


ROOT, TARGET = base.ROOT, base.TARGET
REPORT = ROOT / 'reports/local/m01-popoia-scrub'
SCRIPT = ROOT / 'unreal/trial_m01_popoia_scrub.py'
MASK = REPORT / 'mask/mask-receipt.json'
NW, READY, optics = base.NW, base.READY, base.optics
VIEWS = {**base.VIEWS, 'west-bank': (50.436, 96.022, 3.426, 70.875, -3., 56.)}


def native(editor, method, *args):
    READY(lambda: editor.python(f"unreal._m01_popoia_scrub_tools[{method!r}]({', '.join(repr(a) for a in args)})"))


def verify_render_variant(editor, mode, geometry):
    expected = geometry['scrub_material'] if mode == 'scrub' else geometry['rock_material']
    READY(lambda: editor.python(f'''
import unreal
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
actors=unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
original,=[a for a in actors if a.get_actor_label()=='SM_Beach_5m_Cutout']
assert original.get_actor_enable_collision()
render=[a for a in actors if a.get_actor_label()=='M01 Popoia material-only render trial']
assert len(render)=={int(mode != 'original')}
assert original.get_editor_property('hidden')=={mode != 'original'}
if render:
    component=render[0].static_mesh_component
    assert not render[0].get_actor_enable_collision()
    assert component.get_material(2).get_path_name()=={expected!r}
'''))


def captures(editor, output, scene, mode):
    result = {'captures': {}}
    for site, camera in VIEWS.items():
        view = optics.place(editor, scene, 'baseline', camera)
        for phase in ((20., 23.4) if site == 'island' else (20.,)):
            name = f'{scene}-{mode}-{site}-{phase:g}'
            result['captures'][name] = base.fixed_frame(editor, output, name, view, phase)
    for family, positions in (('route', base.route.probe_plan()), ('island_traces', base.ISLAND_PROBES)):
        trace_path = output / f'{scene}-{mode}-{family}.json'
        optics.collision_traces(editor, trace_path, positions)
        result[family] = NW.west.read_json(trace_path)
    result['water'] = optics.snapshot_zone(editor, output / f'{scene}-{mode}-water.json')
    key = f'{scene}-{mode}-island-live'
    optics.motion.VIEWS[key] = optics.place(editor, scene, 'baseline', VIEWS['island'], live=True)
    optics.motion.record(editor, output, key, 4.5, 5.)
    result['live'] = NW.west.read_json(output / f'{key}.json')
    return result


def record_variant(editor, output, run, scene, mode, repeat, geometry):
    try:
        if mode != 'original':
            native(editor, 'visible_variant', mode)
        with optics.play_current(editor):
            verify_render_variant(editor, mode, geometry)
            result = captures(editor, output, scene, mode) if repeat == 0 else {}
            if scene == 'day':
                optics.place(editor, scene, 'baseline', VIEWS['spawn'], live=True)
                with patch.object(base.profiler, 'TARGET', TARGET):
                    name = f'M01PopoiaScrub-{run}-{mode}-{repeat + 1}'
                    result['gpu'] = base.profiler.profile_csv(editor, output, name)
            print(f'{scene} {mode} #{repeat + 1} complete', flush=True)
            return result
    finally:
        base.script(editor, 'restore')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8027)
    parser.add_argument('--run', required=True)
    parser.add_argument('--prepared', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    preserved = NW.west.read_json(optics.REPORT / 'clone.json')
    base.verify_disk(preserved)
    output = REPORT / args.run
    output.mkdir()
    editor = optics.Editor(TARGET / 'Sanctuary.uproject', args.port)
    if args.prepared:
        READY(lambda: editor.python("assert hasattr(unreal, '_m01_popoia_scrub') and hasattr(unreal, '_m01_popoia_tools')"))
        geometry_receipt = REPORT / 'scrub-geometry.json'
    else:
        geometry_receipt = output / 'scrub-geometry.json'
        READY(lambda: NW.stage.route.load(editor, 'day'))
        READY(lambda: editor.python(f"import runpy; unreal._m01_popoia_tools=runpy.run_path({str(base.SCRIPT)!r}); "
                                    f"unreal._m01_popoia_scrub_tools=runpy.run_path({str(SCRIPT)!r})"))
        base.script(editor, 'configure', str(base.SOURCE_AUDIT), str(output / 'rock-geometry.json'))
        native(editor, 'configure', str(MASK), str(geometry_receipt))
    geometry = NW.west.read_json(geometry_receipt)
    mask = NW.west.read_json(MASK)
    if (not geometry['scrub_face_support_verified'] or geometry['mask_sha256'] != mask['mask_sha256']
            or geometry['mesh_digest'] != mask['previous_native_geometry']['mesh_digest']):
        raise RuntimeError('Expected an unchanged native mesh with the audited scrub subset')
    results = {}
    for scene in ('day', 'morning'):
        READY(lambda: NW.stage.route.load(editor, scene))
        queue = ('original', 'rock', 'scrub')
        if scene == 'day':
            queue += ('scrub', 'rock')
        runs = {mode: [] for mode in queue}
        for mode in queue:
            values = runs[mode]
            values.append(record_variant(editor, output, args.run, scene, mode, len(values), geometry))
        checks = {mode: base.compare(runs['original'][0], runs[mode][0], f'{scene}-{mode}')
                  for mode in ('rock', 'scrub')}
        results[scene] = {'runs': runs, 'checks': checks}
        NW.west.write_json(output / f'{scene}-complete.json', results[scene])
    base.verify_disk(preserved)
    NW.west.write_json(output / 'complete.json', {'disk_verified': True, 'geometry': geometry,
                                                  'views': VIEWS, 'results': results})


if __name__ == '__main__':
    main()
