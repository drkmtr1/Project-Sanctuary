"""Trace the pale mainland shoulder in an isolated copy of the saved Popoiʻa candidate."""

import argparse
import re
import shutil
from unittest.mock import patch

import check_m01_ocean_optics as optics
import check_m01_varied_swash as profiler
from check_m01_water_roughness import fixed_frame
import stage_m01_popoia_scrub_candidate as popoia


ROOT, SOURCE = popoia.ROOT, popoia.TARGET
TARGET = ROOT / '.local/FallRecoveryTrialM01MainlandCover'
REPORT = ROOT / 'reports/local/m01-mainland-cover'
ROUTE, WEST, READY = popoia.route, popoia.west, popoia.ready
VIEWS = {
    'central': (205.067, -17.181, 3.612, 98., -14., 90.),
    'spawn': (189.865, 0., 2.783, 90., 0., 90.),
    'owner': (216., -17., 2.55, 98., -14., 90.),
    'west-bank': (50.309, 95.978, 3.427, 70.875, -3., 90.),
}
UV = [(u, v) for u in (.54, .62, .70, .78, .86, .94, .98)
      for v in (.16, .20, .24, .28, .32, .36, .40, .44, .48, .52, .60, .70)]
DETAIL_CAMERA = (311.4, -79.4, 4.0621, 121., .8, 55.)
SCRIPT = ROOT / 'unreal/trial_m01_mainland_cover.py'
GUIDE = REPORT / 'guide-filtered/audit.json'


def clone():
    if TARGET.exists():
        raise FileExistsError(TARGET)
    popoia.guard(True)
    REPORT.mkdir(exist_ok=True)
    files = popoia.inventory(SOURCE)
    TARGET.mkdir()
    shutil.copy2(SOURCE / 'Sanctuary.uproject', TARGET)
    for folder in ('Build', 'Config', 'Content', 'Plugins', 'Binaries'):
        shutil.copytree(SOURCE / folder, TARGET / folder,
                        ignore=shutil.ignore_patterns('Intermediate', 'DerivedDataCache'))
    manifest = {'source': str(SOURCE), 'target': str(TARGET), 'maps': WEST.hashes(SOURCE), 'files': files}
    WEST.write_json(REPORT / 'clone.json', manifest)
    preserved()


def preserved():
    data = WEST.read_json(REPORT / 'clone.json')
    if (data['source'] != str(SOURCE) or data['target'] != str(TARGET)
            or WEST.hashes(SOURCE) != data['maps'] or WEST.hashes(TARGET) != data['maps']
            or popoia.inventory(SOURCE) != data['files'] or popoia.inventory(TARGET) != data['files']):
        raise RuntimeError('The saved source or isolated assets changed during the trial')


def trace(editor, path, uv=UV):
    editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc=unreal.GameplayStatics.get_player_controller(w,0)
p=unreal.GameplayStatics.get_player_character(w,0)
width,height=pc.get_viewport_size()
actors=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor)
def vector(v,scale=100.):
    return [v.x/scale,-v.y/scale,v.z/scale]
def material(c,slot):
    value=c.get_material(slot)
    return value.get_path_name() if value else None
def mesh(actor):
    return actor.static_mesh_component.get_editor_property('static_mesh')
inventory=[]
for a in actors:
    c=a.static_mesh_component
    if mesh(a):
        inventory.append(dict(label=a.get_actor_label(), asset=mesh(a).get_path_name(),
            materials=[material(c,i) for i in range(c.get_num_materials())],
            hidden=bool(a.get_editor_property('hidden')), location=vector(a.get_actor_location()),
            actor_collision=a.get_actor_enable_collision(), component_collision=str(c.get_collision_enabled())))
def contact(start,end):
    raw=unreal.SystemLibrary.line_trace_single(w,start,end,unreal.TraceTypeQuery.ECC_VISIBILITY,True,
            [p],unreal.DrawDebugTrace.NONE,True)
    hit=raw.to_dict() if raw else {{}}
    if not hit.get('blocking_hit'):
        return None
    return {{'label':hit['hit_actor'].get_actor_label(),'xyz':vector(hit['location']),
             'normal':vector(hit['impact_normal'],1.)}}
rays=[]
for u,v in {uv!r}:
    start,direction=pc.deproject_screen_position_to_world(u*width,v*height)
    rays.append(dict(uv=[u,v],origin=vector(start),direction=vector(direction,1.),
        hit=contact(start,start+direction*250000.)))
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(viewport=[width,height], inventory=inventory, rays=rays),stream,indent=2)
''')


def diagnose(editor):
    READY(lambda: ROUTE.load(editor, 'day'))
    with optics.play_current(editor):
        for site, camera in VIEWS.items():
            optics.place(editor, 'day', 'baseline', camera)
            trace(editor, REPORT / f'{site}-rays.json')


def native(editor, method, *args):
    READY(lambda: editor.python(f"unreal._m01_mainland_tools[{method!r}]({', '.join(repr(a) for a in args)})"))


def sample(editor, scene, variant, repeat, output, warm_tag):
    tag = f'{scene}-{variant}-{repeat + 1}'
    result = {'fixed': {}}
    try:
        if variant == 'cover':
            native(editor, 'assign', True, str(output / f'{tag}-slots.json'))
        with optics.play_current(editor):
            if repeat == 0:
                targets = {**VIEWS, 'popoia-control': (189.865, 0., 2.783, 56.88, 0., 65.)}
                for site, camera in targets.items():
                    view = optics.place(editor, scene, 'baseline', camera)
                    result['fixed'][site] = fixed_frame(editor, output, f'{tag}-{site}', view, 20.)
                path = output / f'{tag}-route.json'
                optics.collision_traces(editor, path, ROUTE.probe_plan())
                result['route'] = WEST.read_json(path)
                result['water'] = optics.snapshot_zone(editor, output / f'{tag}-water.json')
            if scene == 'day':
                optics.place(editor, scene, 'baseline', VIEWS['central'], live=True)
                with patch.object(profiler, 'TARGET', TARGET):
                    result['gpu'] = profiler.profile_csv(editor, output, f'M01Cover-{warm_tag}-{tag}')
        print(f'{tag} complete', flush=True)
        return result
    finally:
        native(editor, 'assign', False)


def compare(base, treatment):
    result = ROUTE.compare_probes(base['route'], treatment['route'])
    if base['water'] != treatment['water']:
        raise RuntimeError('Water identity or configuration changed during the material-only trial')
    for site, baseline in base['fixed'].items():
        compare_capture(baseline, treatment['fixed'][site], site)
    return result


def compare_capture(baseline, candidate, site):
    a, b = baseline['pose'], candidate['pose']
    if (baseline['frame']['dimensions_px'] != candidate['frame']['dimensions_px']
            or a['sun_pitch'] != b['sun_pitch'] or a['waves'] != b['waves']
            or max(abs(x - y) for x, y in zip(a['camera'], b['camera'])) > .004):
        raise RuntimeError(f'Camera, illumination, or wave conditions differ for {site}')


def trial(editor, run):
    output = REPORT / run
    output.mkdir()
    READY(lambda: ROUTE.load(editor, 'day'))
    READY(lambda: editor.python(f"import runpy; unreal._m01_mainland_tools=runpy.run_path({str(SCRIPT)!r})"))
    native(editor, 'configure', str(GUIDE), str(output / 'material.json'))
    results = {}
    for scene in ('day', 'morning'):
        if scene == 'morning':
            READY(lambda: ROUTE.load(editor, scene))
        runs = {'baseline': [], 'cover': []}
        order = ('baseline', 'cover', 'cover', 'baseline') if scene == 'day' else ('baseline', 'cover')
        for variant in order:
            values = runs[variant]
            values.append(sample(editor, scene, variant, len(values), output, run))
        results[scene] = {'runs': runs, 'unchanged_route': compare(runs['baseline'][0], runs['cover'][0])}
        WEST.write_json(output / f'{scene}-complete.json', results[scene])
    preserved()
    WEST.write_json(output / 'complete.json', {'saved_assets_unchanged': True, 'scenes': results})


def detail(editor, run):
    output = REPORT / run
    output.mkdir()
    READY(lambda: editor.python("assert hasattr(unreal, '_m01_mainland_material')"))
    # Camera at the separately traced E311.4/N−79.4 dry contact, looking toward both supported pockets.
    evidence = {}
    for scene in ('day', 'morning'):
        READY(lambda: ROUTE.load(editor, scene))
        evidence[scene] = {}
        for variant in ('baseline', 'cover'):
            tag = f'{scene}-{variant}'
            try:
                if variant == 'cover':
                    native(editor, 'assign', True, str(output / f'{tag}-slots.json'))
                with optics.play_current(editor):
                    view = optics.place(editor, scene, 'baseline', DETAIL_CAMERA)
                    evidence[scene][variant] = fixed_frame(editor, output, tag, view, 20.)
            finally:
                native(editor, 'assign', False)
        compare_capture(evidence[scene]['baseline'], evidence[scene]['cover'], scene)
    preserved()
    WEST.write_json(output / 'complete.json', evidence)


def detail_trace(editor, run):
    output = REPORT / run
    READY(lambda: ROUTE.load(editor, 'day'))
    with optics.play_current(editor):
        optics.place(editor, 'day', 'baseline', DETAIL_CAMERA)
        uv = [(u / 100., v / 1000.) for u in range(26, 99, 4) for v in range(440, 565, 5)]
        trace(editor, output / 'closer-rays.json', uv)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('purpose', choices=('clone', 'diagnose', 'trial', 'detail', 'detail-trace', 'soft-detail'))
    parser.add_argument('--port', type=int, default=8029)
    parser.add_argument('--run', default='matched-cover')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    if args.purpose == 'clone':
        clone()
    else:
        preserved()
        editor = optics.Editor(TARGET / 'Sanctuary.uproject', args.port)
        if args.purpose == 'diagnose':
            diagnose(editor)
        elif args.purpose == 'trial':
            trial(editor, args.run)
        elif args.purpose == 'detail':
            detail(editor, args.run)
        elif args.purpose == 'detail-trace':
            detail_trace(editor, args.run)
        else:
            READY(lambda: editor.python(f"import runpy; unreal._m01_mainland_tools=runpy.run_path({str(SCRIPT)!r})"))
            native(editor, 'set_weight', .77)
            try:
                detail(editor, args.run)
            finally:
                native(editor, 'set_weight', 1.)
        preserved()


if __name__ == '__main__':
    main()
