"""Test tile-aligned near-water coverage in a separate, no-save Varied clone."""

import argparse
from contextlib import contextmanager
import re
import shutil
import time

import capture_m01_waterline_motion as motion
from check_m01_pale_carbonate_sand import fixed_camera
from diagnose_m01_west_water_zone import ZONE, ORIGINAL_BOUNDS, SHIFTED_BOUNDS, frame, set_wave, snapshot_zone, control, STOCK
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_varied_swash import OUTPUT as VARIED, ROOT, TARGET as SOURCE, central, guard, route


TARGET = SOURCE.with_name(SOURCE.name+'WestZoneQA')
TRIAL_BOUNDS = (-1080.,1320.,-552.,744.)
BOUNDED = (-600.,1320.,-552.,360.)
SOURCE_AUDIT = route.REPORTS/'m01-west-near-water-coverage.json'
BOUNDED_AUDIT = route.REPORTS/'m01-west-near-water-bounded-coverage.json'
CLONE = route.REPORTS/'m01-west-water-zone-clone.json'
VIEWS = {
    'west': (-117.,186.,1.93,315.,-17.),
    'shifted-edge': (-161.,181.,2.3,315.,-17.),
    'route-west': (-470.80141,209.170597,3.970743,327.,-16.),
    'western-shallows': (-970.,610.,2.13,319.,-15.),
    'western-limit': (-1040.,690.,2.25,309.,-14.),
    'new-edge': (-593.,268.,4.10,315.,-18.),
    'new-edge-contact': (-593.,337.,2.19,315.,-17.),
    'owner': (216.,-17.,1.84619,98.,-33.),
    'east-control': (462.,-139.,2.16394,86.,-12.),
}
EDITOR_ZONE = ZONE.replace(
    'unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()',
    'unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()')


def clone():
    guard()
    baseline=read_json(VARIED/'reopen.json')['maps']
    if hashes(SOURCE)!=baseline or TARGET.parent.resolve()!=(ROOT/'.local').resolve() or TARGET.exists() or CLONE.exists():
        raise RuntimeError('Expected an unchanged Varied source and fresh disposable clone')
    original=central.files(SOURCE)
    TARGET.mkdir()
    shutil.copy2(SOURCE/'Sanctuary.uproject',TARGET)
    for folder in ('Config','Content','Plugins','Build','Binaries'):
        shutil.copytree(SOURCE/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    if central.files(TARGET)!=original or central.files(SOURCE)!=original:
        raise RuntimeError('The prototype clone or source differs in saved files')
    write_json(CLONE,dict(source=str(SOURCE),target=str(TARGET),maps=baseline,protected=original))


def verify_clone():
    guard()
    manifest=read_json(CLONE)
    if (manifest['source']!=str(SOURCE) or manifest['target']!=str(TARGET)
            or central.files(SOURCE)!=manifest['protected'] or central.files(TARGET)!=manifest['protected']
            or hashes(TARGET)!=manifest['maps']):
        raise RuntimeError('A protected project or cloned file changed')
    return manifest


def edit_zone(editor,bounds,save_state):
    west,east,south,north=bounds
    editor.python(EDITOR_ZONE+f'''
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
previous=settings()
loc=zone.get_actor_location()
zone.set_actor_location(unreal.Vector({(west+east)*50.},{-(north+south)*50.},loc.z),False,True)
zone.set_editor_property('zone_extent',unreal.Vector2D({(east-west)*100.},{(north-south)*100.}))
body.call_method('FillWaterZoneWithOcean')
body.call_method('FillWaterZoneWithOcean')
current=settings()
with open({str(save_state)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(before=previous,after=current),stream,indent=2)
''')
    state=read_json(save_state)
    before,after=state['before'],state['after']
    assert after['world_bounds_m']==list(bounds),state
    assert after['ocean_extent']==after['extent']
    for key in ('far_material','far_extent_cm','resolution','tile_cm','local_tessellation',
                'ocean_position','ocean_material','wave_asset','collision'):
        if before[key]!=after[key]:
            raise RuntimeError(f'Changing the render bounds unexpectedly changed {key}')
    return state


@contextmanager
def play_current(editor):
    central.ready(lambda: editor.python('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()'))
    time.sleep(8.)
    try:
        yield
    finally:
        editor.python('''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
if w:
    unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1')
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
''')
        time.sleep(2.)


def place(editor,scene,name):
    east,north,z,heading,pitch=VIEWS[name]
    fixed_camera(editor,dict(E=east,N=north,feet=z-.96,grid_heading_deg=heading),pitch)
    return scene,east,north,heading,pitch


def collision_traces(editor,output,points):
    editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
p=unreal.GameplayStatics.get_player_character(w,0)
assert w and p
rows=[]
for e,n in {points!r}:
    result=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(e*100,-n*100,1200),
        unreal.Vector(e*100,-n*100,-200),unreal.TraceTypeQuery.ECC_VISIBILITY,True,
        [p],unreal.DrawDebugTrace.NONE,True)
    fields=result.to_dict() if result else {{}}
    if not fields.get('blocking_hit'):
        rows.append(None)
        continue
    location,normal=fields['location'],fields['impact_normal']
    rows.append(dict(actor=fields['hit_actor'].get_actor_label(),
        xyz=[location.x/100.,-location.y/100.,location.z/100.],normal_xyz=[normal.x,-normal.y,normal.z]))
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(vertical=rows),stream,indent=2)
''')


def capture_mode(editor,output,scene,mode,bounds,diagnosis,bounded,edge_only):
    central.ready(lambda: route.load(editor,scene))
    shots={}
    try:
        if bounds!=ORIGINAL_BOUNDS:
            central.ready(lambda:edit_zone(editor,bounds,output/f'{scene}-{mode}-editor-zone.json'))
        with play_current(editor):
            state=snapshot_zone(editor,output/f'{scene}-{mode}-runtime-zone.json')
            if (state['world_bounds_m']!=list(bounds) or state['ocean_extent']!=state['extent']
                    or max(abs(x-y) for x,y in zip(state['ocean_render_center'],state['center'][:2]))>1.
                    or state['collision'][1] or 'NO_COLLISION' not in state['collision'][0]):
                raise RuntimeError(f'The PIE native mesh or collision differs from the requested control: {state}')
            names=(('west','shifted-edge') if diagnosis else
                ('west','route-west','western-shallows','western-limit','owner','east-control') if scene=='day'
                else ('west','route-west','western-shallows','western-limit'))
            if bounded:
                names+=('new-edge',)
            if edge_only:
                names=('new-edge-contact',)
            for name in names:
                view=place(editor,scene,name)
                phases=(6.,20.,32.) if name in ('west','new-edge-contact') and not diagnosis else (20.,)
                for phase in phases:
                    tag=f'{scene}-{name}-{mode}-{int(phase):02}'
                    shots[tag]=frame(editor,output,tag,view,phase)
                if diagnosis and mode=='shifted':
                    with control(editor,'far-off'):
                        tag=f'{scene}-{name}-{mode}-without-far'
                        shots[tag]=frame(editor,output,tag,view)
                if not diagnosis and name in ('west','new-edge','new-edge-contact'):
                    set_wave(editor,-1.)
                    time.sleep(1.5)
                    target=output/f'motion-{mode}'
                    target.mkdir(exist_ok=True)
                    key=f'{scene}-{name}'
                    motion.VIEWS[key]=view
                    motion.record(editor,target,key,12.,6.)
                print(scene,name,mode,'captured',flush=True)
            if not (diagnosis or edge_only):
                central.ready(lambda:collision_traces(
                    editor,output/f'{scene}-{mode}-collision.json',route.probe_plan()))
    finally:
        if bounds!=ORIGINAL_BOUNDS:
            central.ready(lambda:edit_zone(editor,ORIGINAL_BOUNDS,output/f'{scene}-{mode}-restored-zone.json'))
    return shots


def compare(shots,output,diagnosis,edge_only):
    controls={}
    for tag,evidence in shots.items():
        if tag.endswith('without-far'):
            continue
        site,_,phase=tag.rsplit('-',2)
        view=(site,phase)
        current=evidence['snapshot']
        if view in controls:
            base=controls[view]
            a,b=base['camera'],current['camera']
            if (max(abs(a[i]-b[i]) for i in (0,1,2,4,5))>.002 or abs((a[3]-b[3]+180.)%360.-180.)>.002
                    or base['waves']!=current['waves'] or base['sun_pitch']!=current['sun_pitch']):
                raise RuntimeError(f'Camera, waves or illumination changed at {tag}')
        controls[view]=current
    if diagnosis:
        return {}
    tests={}
    if not edge_only:
        for scene in ('day','morning'):
            baseline=read_json(output/f'{scene}-baseline-collision.json')
            tests[scene]=route.compare_probes(baseline,read_json(output/f'{scene}-expanded-collision.json'))
    for path in output.glob('motion-*/*.json'):
        if not path.name.endswith(('-before.json','-after.json')):
            sample=read_json(path)
            motion.sampled_clip(path.parent/path.stem,sample['frames'])
    return tests


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('clone','diagnose','trial','bounded','edge'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--port',default=8021,type=int)
    args=parser.parse_args()
    if args.action=='clone':
        clone()
        return
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple run label')
    manifest=verify_clone()
    edge_only=args.action=='edge'
    bounded=args.action in ('bounded','edge')
    coverage=read_json(BOUNDED_AUDIT if bounded else SOURCE_AUDIT)
    if coverage['old_bounds']!=list(ORIGINAL_BOUNDS) or coverage['trial_bounds']!=list(TRIAL_BOUNDS):
        raise RuntimeError('Expected the audited tile-aligned western reach')
    if bounded and coverage['bounded_bounds']!=list(BOUNDED):
        raise RuntimeError('The bounded extent must match the audited dry-route coverage')
    output=route.REPORTS/f'm01-west-near-water-{args.run}'
    output.mkdir()
    editor=motion.Editor(TARGET/'Sanctuary.uproject',args.port)
    diagnosis=args.action=='diagnose'
    initial={}
    try:
        editor.python(f'''
import unreal
unreal._m01_west_stock=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset({STOCK!r})
assert unreal._m01_west_stock
''')
        for scene in ('day',) if diagnosis else ('day','morning'):
            assigned=('shifted',SHIFTED_BOUNDS) if diagnosis else ('expanded',BOUNDED if bounded else TRIAL_BOUNDS)
            for mode,bounds in [('baseline',ORIGINAL_BOUNDS),assigned]:
                initial.update(capture_mode(editor,output,scene,mode,bounds,diagnosis,bounded,edge_only))
    finally:
        verify_clone()
    collision=compare(initial,output,diagnosis,edge_only)
    write_json(output/'complete.json',dict(identity=editor.identity,collision=collision,frames=initial,
        maps=manifest['maps'],bounds=list(assigned[1]),water_approx_m=.825))


if __name__=='__main__':
    main()
