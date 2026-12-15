"""Run the audited Popoiʻa material-only trial on the isolated native maps."""

import argparse
import re
from unittest.mock import patch

import check_m01_daylight_route as route
import check_m01_ocean_optics as optics
import check_m01_varied_swash as profiler
from check_m01_water_roughness import fixed_frame, verify_disk


ROOT, TARGET = optics.ROOT, optics.TARGET
REPORT = ROOT / 'reports/local/m01-popoia-rock'
SOURCE_AUDIT = REPORT / 'source-audit.json'
SCRIPT = ROOT / 'unreal/trial_m01_popoia_material.py'
NW = optics.northwest
READY = NW.stage.ready
ISLAND_PROBES = [(e, n) for e in range(605, 721, 9) for n in range(261, 361, 9)]
VIEWS = {
    'spawn': (190., 0., 2.57, 90., 0., 90.),
    'island': (190., 0., 2.57, 56.88, 0., 34.45),
    'central': (216., -17., 2.54, 98., -14., 90.),
}


def script(editor, method, *args):
    READY(lambda: editor.python(f"unreal._m01_popoia_tools[{method!r}]({', '.join(repr(a) for a in args)})"))


def run_mode(editor, output, run, scene, mode, repeat):
    try:
        if mode != 'original':
            script(editor, 'visible_variant', mode)
        with optics.play_current(editor):
            result = {}
            if repeat == 0:
                result['captures'] = {}
                for site, camera in VIEWS.items():
                    view = optics.place(editor, scene, 'baseline', camera)
                    for phase in ((20., 23.4) if site == 'island' else (20.,)):
                        name = f'{scene}-{mode}-{site}-{phase:g}'
                        result['captures'][name] = fixed_frame(editor, output, name, view, phase)
                file = output / f'{scene}-{mode}-route.json'
                optics.collision_traces(editor, file, route.probe_plan())
                result['route'] = NW.west.read_json(file)
                file = output / f'{scene}-{mode}-island-traces.json'
                optics.collision_traces(editor, file, ISLAND_PROBES)
                result['island_traces'] = NW.west.read_json(file)
                result['water'] = optics.snapshot_zone(editor, output / f'{scene}-{mode}-water.json')
            if scene == 'day' and mode in ('original', 'rock'):
                optics.place(editor, scene, 'baseline', VIEWS['spawn'], live=True)
                with patch.object(profiler, 'TARGET', TARGET):
                    result['gpu'] = profiler.profile_csv(editor, output, f'M01Popoia-{run}-{mode}-{repeat + 1}')
            print(f'{scene} {mode} #{repeat + 1} complete', flush=True)
            return result
    finally:
        script(editor, 'restore')


def compare(original, other, label):
    route_result = route.compare_probes(original['route'], other['route'])
    if original['island_traces'] != other['island_traces']:
        raise RuntimeError(f'An island collision result changed for {label}')
    if any(original['water'][key] != other['water'][key] for key in original['water'] if key != 'wave_asset'):
        raise RuntimeError(f'Water geometry or settings changed for {label}')
    for a, b in zip(original['captures'].values(), other['captures'].values()):
        first, second = a['pose'], b['pose']
        if (a['frame']['dimensions_px'] != b['frame']['dimensions_px']
                or a['wave_override'] != b['wave_override'] or first['waves'] != second['waves']
                or first['sun_pitch'] != second['sun_pitch']
                or max(abs(x-y) for x, y in zip(first['camera'], second['camera'])) > .004):
            raise RuntimeError(f'A view, lighting or water geometry changed for {label}')
    return {'route': route_result, 'island_exact_trace_count': len(original['island_traces']['vertical']),
            'island_trace_hits': sum(row is not None for row in original['island_traces']['vertical'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8026)
    parser.add_argument('--run', required=True)
    parser.add_argument('--prepared', action='store_true',
                        help='Use the exact verified geometry receipt and the still-running editor that produced it.')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    output = REPORT / args.run
    output.mkdir()
    baseline = NW.west.read_json(optics.REPORT / 'clone.json')
    verify_disk(baseline)
    editor = optics.Editor(TARGET / 'Sanctuary.uproject', args.port)
    if args.prepared:
        geometry_path = REPORT / 'geometry-receipt.json'
        READY(lambda: editor.python("assert hasattr(unreal, '_m01_popoia') and hasattr(unreal, '_m01_popoia_tools')"))
    else:
        geometry_path = output / 'geometry-receipt.json'
        READY(lambda: NW.stage.route.load(editor, 'day'))
        READY(lambda: editor.python(f"import runpy; unreal._m01_popoia_tools=runpy.run_path({str(SCRIPT)!r})"))
        script(editor, 'configure', str(SOURCE_AUDIT), str(geometry_path))
    geometry = NW.west.read_json(geometry_path)
    if not geometry['whole_mesh_winding_and_positions_equal_at_0_01_cm']:
        raise RuntimeError('Expected an unchanged geometry signature')
    results = {}
    for scene in ('day', 'morning'):
        READY(lambda: NW.stage.route.load(editor, scene))
        queue = ('original', 'roundtrip', 'rock')
        if scene == 'day':
            queue += ('rock', 'original')
        runs = {name: [] for name in queue}
        for mode in queue:
            records = runs[mode]
            records.append(run_mode(editor, output, args.run, scene, mode, len(records)))
        checks = {mode: compare(runs['original'][0], runs[mode][0], f'{scene}-{mode}')
                  for mode in ('roundtrip', 'rock')}
        results[scene] = {'runs': runs, 'checks': checks}
        NW.west.write_json(output / f'{scene}-complete.json', results[scene])
    verify_disk(baseline)
    NW.west.write_json(output / 'complete.json', {'disk_verified': True, 'geometry': geometry,
                                                  'views': VIEWS, 'results': results})


if __name__ == '__main__':
    main()
