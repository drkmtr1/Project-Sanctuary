"""Compare reversible central shoreline shading on the saved FineSandEV020 scene."""

import argparse
import json
import re
import time
from contextlib import contextmanager

import capture_m01_waterline_motion as time_series
import check_m01_daylight_route as route
import check_m01_dry_wedge_lighting as timing
from check_m01_pale_carbonate_sand import fixed_camera
from stage_m01_daylight_50 import hashes, immutable_content, read_json, write_json
from stage_m01_fine_sand_exposure import OUTPUT as EXPOSURE, ROOT, TARGET


SOURCE = ROOT/'unreal/trial_m01_central_shore_transition.py'
GUIDE = ROOT/'data/derived/m01_finesand_central_shore_transition/manifest.json'
INVENTORY = ROOT/'reports/local/m01-central-shore-inventory'
VIEWS = {
    'central-shallows': ('day',17.553,112.216,36.,-22.),
    'owner-contact': time_series.VIEWS['contact-e216'],
    'owner-heading': time_series.VIEWS['owner-e216-down'],
    'outside-guide': time_series.VIEWS['e462-east'],
    'morning-shore': time_series.VIEWS['e145-morning'],
}
PHASES = ((6.,1.8),(20.,3.1),(32.,4.3))
MODES = ('baseline','damp','combined')


def inventory(editor, output):
    editor.python(f'''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ocean, = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.WaterBodyOcean)
basin = ocean.get_actor_location()
material = ocean.get_water_body_component().get_water_material()
chain = []
while material:
    chain.append(dict(name=material.get_path_name(), type=material.get_class().get_name()))
    material = material.get_editor_property('parent') if isinstance(material,unreal.MaterialInstanceConstant) else None
rows = []
for actor in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.StaticMeshActor):
    component = actor.static_mesh_component
    mesh = component.get_editor_property('static_mesh')
    if not mesh:
        continue
    loc, rot, scale = actor.get_actor_location(), actor.get_actor_rotation(), actor.get_actor_scale3d()
    center, extent = actor.get_actor_bounds(False)
    materials = [component.get_material(slot) for slot in range(component.get_num_materials())]
    rows.append(dict(label=actor.get_actor_label(), mesh=mesh.get_path_name(), hidden=actor.get_editor_property('hidden'),
        visible=component.is_visible() and not component.get_editor_property('hidden_in_game'),
        position=[loc.x,loc.y,loc.z], rotation=[rot.pitch,rot.yaw,rot.roll], scale=[scale.x,scale.y,scale.z],
        bounds=[(center.x-extent.x)/100.,(-center.y-extent.y)/100.,(center.x+extent.x)/100.,(-center.y+extent.y)/100.],
        materials=[item.get_path_name() for item in materials if item], collision=repr(component.get_collision_enabled())))
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(world=w.get_path_name(),basin_position=[basin.x,basin.y,basin.z],material_chain=chain,actors=rows),
        stream,indent=2)
''')


@contextmanager
def assign(editor, mode):
    if mode == 'baseline':
        yield
        return
    try:
        editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ocean, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
body = ocean.get_water_body_component()
original = body.get_water_material()
assert original.get_path_name() == '/Water/Materials/WaterSurface/Water_Material_Ocean.Water_Material_Ocean'
trial = unreal._m01_shore_transition
unreal._shore_transition_restore = (body,original,[])
slots = unreal._shore_transition_restore[2]
for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor):
    c = a.static_mesh_component
    for i in range(c.get_num_materials()):
        m = c.get_material(i)
        if not m or m.get_name() not in trial['terrain']:
            continue
        slots.append((c,i,m,c.get_editor_property('static_mesh'),c.get_collision_enabled()))
        c.set_material(i,trial['terrain'][m.get_name()])
assert len(slots) == 21, len(slots)
if {mode == 'combined'!r}:
    body.set_water_material(trial['ocean'])
    assert body.get_water_material() == trial['ocean']
    assert body.get_water_material_instance()
''')
        time.sleep(3.)
        yield
    finally:
        editor.python('''
import unreal
if hasattr(unreal,'_shore_transition_restore'):
    body, original, slots = unreal._shore_transition_restore
    body.set_water_material(original)
    for component,index,material,mesh,collision in slots:
        assert component.get_editor_property('static_mesh') == mesh
        assert component.get_collision_enabled() == collision
        component.set_material(index,material)
    del unreal._shore_transition_restore
''')


def phase(editor, wave, foam, mode):
    editor.python(f'''
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {wave}')
assert abs(unreal.SystemLibrary.get_console_variable_float_value('r.Water.OverrideWavesTime')-{wave}) < .01
if {mode == 'combined'!r}:
    ocean, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
    mid = ocean.get_water_body_component().get_water_material_instance()
    assert mid
    mid.set_scalar_parameter_value('M01SwashClock',{foam})
    mid.set_scalar_parameter_value('M01SwashLive',{1. if wave < 0. else 0.})
    assert abs(mid.get_scalar_parameter_value('M01SwashClock')-{foam}) < .001
    assert abs(mid.get_scalar_parameter_value('M01SwashLive')-{1. if wave < 0. else 0.}) < .001
''')


def place(editor, output, name, mode):
    plan = VIEWS[name]
    if name == 'central-shallows':
        _, e, n, heading, pitch = plan
        fixed_camera(editor,dict(E=e,N=n,feet=1.898,grid_heading_deg=heading),pitch)
    else:
        time_series.camera_and_waves(editor,output,f'{name}-{mode}-location',plan)
    return plan


def ground(editor, output):
    points = route.probe_plan()[::9]
    editor.python(f'''
import json,unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p = unreal.GameplayStatics.get_player_character(w,0)
rows = []
for e,n in {points!r}:
    trace = unreal.SystemLibrary.line_trace_single(w,unreal.Vector(e*100,-n*100,1100),
        unreal.Vector(e*100,-n*100,-200),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[p],unreal.DrawDebugTrace.NONE,True)
    hit = trace.to_dict()
    assert hit['blocking_hit'], (e,n)
    location, normal = hit['location'], hit['impact_normal']
    rows.append(dict(actor=hit['hit_actor'].get_actor_label(),xyz=[location.x/100.,-location.y/100.,location.z/100.],
                     normal_xyz=[normal.x,-normal.y,normal.z]))
with open({str(output)!r},'x',encoding='utf-8') as f:
    json.dump(dict(vertical=rows),f,indent=2)
''')
    return read_json(output)


def view_captures(editor, output, mode, name, frames, full):
    plan = place(editor,output,name,mode)
    phases = PHASES if mode != 'damp' and name != 'outside-guide' and full else (PHASES[1],)
    for wave, foam in phases:
        phase(editor,wave,foam,mode)
        time.sleep(2.)
        tag = f'{name}-{mode}-{int(wave):02}'
        pose = time_series.snapshot(editor,output/f'{tag}.json',plan,wave)
        reference = frames[f'{name}-baseline-{int(wave):02}'] if mode != 'baseline' else pose
        assert max(abs(a-b) for a,b in zip(reference['camera'],pose['camera'])) < .003
        assert reference['waves'] == pose['waves'] and reference['sun_pitch'] == pose['sun_pitch']
        frames[tag] = {**pose, 'image':time_series.capture(editor,pose['world_path'],output/f'{tag}.png')}
        print(tag,flush=True)
    if full and mode != 'damp' and name in ('central-shallows','owner-contact','morning-shore'):
        phase(editor,-1.,0.,mode)
        time.sleep(2.)
        destination = output/f'motion-{mode}'
        destination.mkdir(exist_ok=True)
        time_series.VIEWS[name] = plan
        time_series.record(editor,destination,name,8.,6.)


def profile(editor, output, run):
    timing.CSV_ROOT = TARGET/'Saved/Profiling/CSV'
    stats = []
    for index,mode in enumerate(('baseline','combined','combined','baseline')):
        with assign(editor,mode):
            place(editor,output,'central-shallows',f'profile-{index}')
            phase(editor,-1.,0.,mode)
            time.sleep(6.)
            name = f'm01_central_shore_{run}_{index}'
            values = timing.wait_csv(editor,name,output)
            stats.append(dict(mode=mode,stats=values))
            print('profile',mode,values['GPUTime'],flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run')
    mode.add_argument('--inventory',type=str,help='Capture a fresh day/morning inventory directory')
    parser.add_argument('--port',type=int,default=8021)
    parser.add_argument('--screen',action='store_true')
    args = parser.parse_args()
    if args.run and not re.fullmatch(r'[A-Za-z0-9_]+',args.run):
        parser.error('Use a fresh simple label')
    maps = read_json(EXPOSURE/'reopen.json')['maps']
    preserved = immutable_content(TARGET)
    if hashes(TARGET) != maps:
        raise RuntimeError('Expected the verified FineSandEV020 maps')
    if args.inventory:
        if args.screen:
            parser.error('Screen is available only during a capture run')
        if not re.fullmatch(r'[A-Za-z0-9_-]+',args.inventory):
            parser.error('Use a fresh simple inventory folder name under reports/local')
        output = INVENTORY.with_name(args.inventory)
        output.mkdir()
        editor = time_series.Editor(TARGET/'Sanctuary.uproject',args.port)
        try:
            for scene in ('day','morning'):
                with time_series.play(editor,scene):
                    inventory(editor,output/f'{scene}.json')
        finally:
            if hashes(TARGET) != maps or immutable_content(TARGET) != preserved:
                raise RuntimeError('Capturing inventory altered saved project files')
        return
    guide = read_json(GUIDE)
    if time_series.digest(GUIDE.with_name('central_shore.png')) != guide['sha256']:
        raise RuntimeError('The generated shore guide hash differs from its audited manifest')
    output = route.REPORTS/f'm01-central-shore-transition-{args.run}'
    output.mkdir()
    editor = time_series.Editor(TARGET/'Sanctuary.uproject',args.port)
    coverage = {}
    performance = []
    frames = {}
    try:
        editor.python('import runpy; runpy.run_path('+repr(str(SOURCE))+',init_globals={"RUN_TAG":'+repr(args.run)+'})')
        print('compiled unsaved materials',flush=True)
        for scene in ('day','morning'):
            if args.screen and scene == 'morning':
                break
            with time_series.play(editor,scene):
                for mode in MODES:
                    with assign(editor,mode):
                        if scene == 'day' and not args.screen:
                            coverage[mode] = ground(editor,output/f'{mode}-ground.json')
                        for name, view in VIEWS.items():
                            if view[0] != scene:
                                continue
                            if (mode=='damp' or args.screen) and name!='central-shallows':
                                continue
                            view_captures(editor,output,mode,name,frames,not args.screen)
                if scene == 'day' and not args.screen:
                    performance = profile(editor,output,args.run)
    finally:
        if hashes(TARGET) != maps or immutable_content(TARGET) != preserved:
            raise RuntimeError('The transient experiment altered saved project files')
    checks = {mode:route.compare_probes(coverage['baseline'],coverage[mode]) for mode in MODES[1:]} if coverage else {}
    for path in output.glob('motion-*/*.json'):
        if not path.name.endswith(('-before.json','-after.json')):
            data = read_json(path)
            time_series.sampled_clip(path.parent/path.stem,data['frames'])
    write_json(output/'complete.json',dict(editor=editor.identity,guide_sha256=guide['sha256'],
        fixed_frames=frames,ground=checks,profile=performance,saved_maps=maps))


if __name__ == '__main__':
    main()
