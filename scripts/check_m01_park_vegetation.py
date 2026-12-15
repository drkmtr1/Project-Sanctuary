"""Compare small, reversible native park planting from existing West600 assets."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import time

import capture_m01_waterline_motion as motion
import check_m01_dry_wedge_lighting as timing
from check_m01_pale_carbonate_sand import fixed_camera
from check_m01_west_near_water_trial import collision_traces, play_current
from diagnose_m01_west_water_zone import frame, set_wave
from stage_m01_fine_sand_exposure import ready
import stage_m01_west_zone as west


ROOT,route,central = west.ROOT,west.route,west.central
TARGET=ROOT/'.local/West600ParkPlantingQA'
PLAN=route.REPORTS/'m01-west600-planting-plan.json'
MANIFEST=route.REPORTS/'m01-west600-planting-clone.json'
PREFIX='M01 Park Planting Trial '
ASSETS={
    'palm':('/Game/ThirdPartyLocal/FreeGame3D/CoconutPalm/SM_CoconutPalm_Approx',),
    'scrub':('/Game/ThirdPartyLocal/PolyHaven/Searsia/SM_a','/Game/ThirdPartyLocal/PolyHaven/Searsia/SM_b'),
}
CAMERAS={
    'north':(-222.,151.,132.,-7.),
    'central':(-57.,141.,155.,-7.),
    'south':(175.,-14.,211.,-8.),
    'sea-control':(216.,-17.,98.,-17.),
}
GROUND={'SM_Beach_5m_Cutout','SM_Shore_1m_Provisional','NOAA background 10m - provisional missing cells'}


def clone():
    west.guard()
    if TARGET.parent.resolve()!=(ROOT/'.local').resolve() or TARGET.exists() or MANIFEST.exists():
        raise RuntimeError('Expected a fresh local West600 visual test copy')
    maps=west.read_json(west.OUTPUT/'reopen.json')['maps']
    files=central.files(west.TARGET)
    if west.hashes(west.TARGET)!=maps:
        raise RuntimeError('The verified West600 source maps changed')
    TARGET.mkdir()
    shutil.copy2(west.TARGET/'Sanctuary.uproject',TARGET)
    for folder in ('Config','Content','Build','Plugins','Binaries'):
        shutil.copytree(west.TARGET/folder,TARGET/folder,ignore=shutil.ignore_patterns('Intermediate','DerivedDataCache'))
    if central.files(TARGET)!=files:
        raise RuntimeError('The planting clone did not exactly copy the source')
    west.write_json(MANIFEST,dict(source=str(west.TARGET),target=str(TARGET),files=files,maps=maps))


def guard():
    manifest=west.read_json(MANIFEST)
    if (manifest['source']!=str(west.TARGET) or manifest['target']!=str(TARGET)
            or central.files(west.TARGET)!=manifest['files'] or central.files(TARGET)!=manifest['files']
            or west.hashes(TARGET)!=manifest['maps']):
        raise RuntimeError('The provisional test or prior project modified protected saved files')
    return manifest


def plants(editor,output,plan,refined):
    editor.python(f'''
import json,math,unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert not any(actor.get_actor_label().startswith({PREFIX!r}) for actor in actors.get_all_level_actors())
mesh={{kind:[assets.load_asset(path) for path in paths] for kind,paths in {ASSETS!r}.items()}}
assert all(asset for materials in mesh.values() for asset in materials)

def surface(e,n):
    x,y=e*100.,-n*100.
    result=unreal.SystemLibrary.line_trace_single(world,unreal.Vector(x,y,1200.),unreal.Vector(x,y,-250.),
        unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
    hit=result.to_dict() if result else {{}}
    if not hit.get('blocking_hit') or hit['hit_actor'].get_actor_label() not in {GROUND!r}:
        return None
    return hit

def bearing(e,n):
    return math.degrees(math.atan2(e,n))%360.

def angle_between(a,b):
    return abs((a-b+180.)%360.-180.)

def seen(eye,end):
    result=unreal.SystemLibrary.line_trace_single(world,eye,end,unreal.TraceTypeQuery.ECC_VISIBILITY,
        True,[],unreal.DrawDebugTrace.NONE,True)
    return not result or not result.to_dict()['blocking_hit']

cameras={{}}
for name,(e,n,heading,pitch) in {CAMERAS!r}.items():
    if name=='sea-control':
        cameras[name]=[e,n,.88619,heading,pitch]
        continue
    result=surface(e,n)
    assert result, (name,e,n)
    feet=result['location'].z/100.
    assert feet>.96, (name,feet)
    cameras[name]=[e,n,feet,heading,pitch]

rows=[]
existing_palms=[actor.get_actor_location() for actor in actors.get_all_level_actors()
    if 'palm' in actor.get_actor_label().lower() and 'trunk' not in actor.get_actor_label().lower()]
for pocket,kinds in {plan!r}.items():
    if {refined!r} and pocket=='south':
        continue
    camera_e,camera_n,feet,heading,pitch=cameras[pocket]
    eye=unreal.Vector(camera_e*100.,-camera_n*100.,(feet+1.65369)*100.)
    accepted=[]
    for kind,candidates in kinds.items():
        target=1 if kind=='palm' else 3 if {refined!r} else 4
        count=0
        for candidate in candidates:
            e,n=candidate['xy_m']
            if any(math.hypot(e-other['east_m'],n-other['north_m'])<2.25 for other in accepted):
                continue
            direction=bearing(e-camera_e,n-camera_n)
            if {refined!r} and kind=='palm' and any(
                    800.<math.hypot(old.x-eye.x,old.y-eye.y)<9000.
                    and angle_between(direction,bearing(old.x-eye.x,eye.y-old.y))<7. for old in existing_palms):
                continue
            hits=[surface(e+de,n+dn) for de,dn in [(0.,0.),(-.45,0.),(.45,0.),(0.,-.45),(0.,.45)]]
            if any(item is None or item['location'].z<112. or item['impact_normal'].z<.87 for item in hits):
                continue
            heights=[item['location'].z for item in hits]
            if max(heights)-min(heights)>34.:
                continue
            height=heights[0]
            scl=candidate['scale']
            if {refined!r} and kind=='palm':
                scl*=.73
            asset=mesh[kind][candidate['variant']%len(mesh[kind])]
            actor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(e*100.,-n*100.,height),
                unreal.Rotator(pitch=0.,yaw=candidate['yaw_deg'],roll=0.))
            actor.set_actor_label({PREFIX!r}+pocket+' '+kind+' '+str(count+1))
            component=actor.static_mesh_component
            component.set_static_mesh(asset)
            component.set_collision_profile_name('NoCollision')
            actor.set_actor_enable_collision(False)
            actor.set_actor_scale3d(unreal.Vector(scl,scl,.73*scl if kind=='scrub' else scl))
            center,extent=actor.get_actor_bounds(False)
            spawn=actor.get_actor_location()
            radius=math.hypot(extent.x+abs(center.x-spawn.x),extent.y+abs(center.y-spawn.y))/100.
            clearance=candidate['route_distance_m']-radius
            assert radius>0.
            if clearance<5. or candidate['park_margin_m']<radius or (kind=='scrub' and not .30<=2.*extent.z/100.<=1.45):
                actors.destroy_actor(actor)
                continue
            spawn.z+=height-(center.z-extent.z)-(6. if kind=='scrub' else 8.)
            actor.set_actor_location(spawn,False,True)
            new_center,new_extent=actor.get_actor_bounds(False)
            assert abs(new_center.z-new_extent.z-height+(6. if kind=='scrub' else 8.))<1., actor.get_actor_label()
            assert not actor.get_actor_enable_collision() and component.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION
            if {refined!r}:
                subject=unreal.Vector(e*100.,-n*100.,height+new_extent.z*(1.55 if kind=='scrub' else 1.18))
                altitude=math.degrees(math.atan2(subject.z-eye.z,math.hypot(subject.x-eye.x,subject.y-eye.y)))
                if angle_between(heading,direction)>29. or abs(altitude-pitch)>22. or not seen(eye,subject):
                    actors.destroy_actor(actor)
                    continue
            accepted.append(dict(label=actor.get_actor_label(),east_m=e,north_m=n,ground_m=height/100.,
                base_m=(new_center.z-new_extent.z)/100.,height_m=2.*new_extent.z/100.,radius_m=radius,
                route_clearance_m=clearance,park_clearance_m=candidate['park_margin_m']-radius,
                ground_actor=hits[0]['hit_actor'].get_actor_label(),material_count=component.get_num_materials(),
                ground_span_m=(max(heights)-min(heights))/100.,asset=asset.get_path_name(),canopy_class=candidate['canopy_class']))
            count+=1
            if count==target:
                break
        if {refined!r} and kind=='scrub' and pocket=='north':
            assert count>=1, (pocket,kind,count)
        elif not ({refined!r} and kind=='scrub'):
            assert count==target, (pocket,kind,count)
    rows.extend(accepted)
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(plants=rows,cameras=cameras),stream,indent=2)
''')
    return west.read_json(output)


def remove(editor):
    editor.python(f'''
import unreal
from pathlib import Path
assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path({str(TARGET)!r}).resolve()
assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for actor in actors.get_all_level_actors():
    if actor.get_actor_label().startswith({PREFIX!r}):
        assert actors.destroy_actor(actor)
''')


def visible(editor,shown,count):
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
found=[actor for actor in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor)
    if actor.get_actor_label().startswith({PREFIX!r})]
assert len(found)=={count!r}
for actor in found:
    actor.set_actor_hidden_in_game({not shown!r})
    assert not actor.get_actor_enable_collision()
''')


def place(editor,scene,planned):
    e,n,feet,heading,pitch=planned
    fixed_camera(editor,dict(E=e,N=n,feet=feet,grid_heading_deg=heading),pitch)
    return scene,e,n,heading,pitch


def profile(editor,output,planned,run,count):
    timing.CSV_ROOT=TARGET/'Saved/Profiling/CSV'
    place(editor,'day',planned)
    results=[]
    for index,shown in enumerate((False,True,True,False)):
        visible(editor,shown,count)
        set_wave(editor,20.)
        time.sleep(6.)
        stats=timing.wait_csv(editor,f'm01_park_planting_{run}_{index}',output)
        results.append(dict(planting=shown,stats=stats))
        print('GPU profile',shown,stats.get('GPUTime'),flush=True)
    return results


def run(label,port,refined):
    manifest=guard()
    plan=west.read_json(PLAN)
    for value in plan['sources'].values():
        if west.digest(ROOT/value['path'])!=value['sha256']:
            raise RuntimeError('The audited placement source inputs changed')
    output=route.REPORTS/f'm01-west600-planting-{label}'
    output.mkdir()
    editor=motion.Editor(TARGET/'Sanctuary.uproject',port)
    collision,frames,inventories={}, {}, {}
    profile_stats=[]
    try:
        for scene in ('day','morning'):
            ready(lambda:route.load(editor,scene))
            try:
                inventory=ready(lambda:plants(editor,output/f'{scene}-plants.json',plan['pockets'],refined))
                inventories[scene]=inventory
                if inventory!=inventories['day']:
                    raise RuntimeError('Morning terrain or approved placement differs from daylight')
                count=len(inventory['plants'])
                print(scene,'planting',count,'existing assets',flush=True)
                with play_current(editor):
                    for mode,shown in (('baseline',False),('plants',True)):
                        visible(editor,shown,count)
                        path=output/f'{scene}-{mode}-collision.json'
                        collision_traces(editor,path,route.probe_plan())
                        for name,planned in inventory['cameras'].items():
                            view=place(editor,scene,planned)
                            tag=f'{scene}-{name}-{mode}'
                            frames[tag]=frame(editor,output,tag,view)
                            print(tag,flush=True)
                    if scene=='day':
                        profile_stats=profile(editor,output,inventory['cameras']['north' if refined else 'central'],label,count)
            finally:
                ready(lambda:remove(editor))
            collision[scene]=route.compare_probes(west.read_json(output/f'{scene}-baseline-collision.json'),
                west.read_json(output/f'{scene}-plants-collision.json'))
    finally:
        guard()
    for scene,inventory in inventories.items():
        for name in inventory['cameras']:
            before=frames[f'{scene}-{name}-baseline']['snapshot']
            after=frames[f'{scene}-{name}-plants']['snapshot']
            if (max(abs(a-b) for a,b in zip(before['camera'],after['camera']))>.002
                    or any(before[key]!=after[key] for key in ('waves','sun_pitch','material','sun_cast_shadows'))):
                raise RuntimeError(f'Matched lighting, water or camera drift at {scene} {name}')
    west.write_json(output/'complete.json',dict(editor=editor.identity,frames=frames,inventory=inventories,
        profile=profile_stats,collision=collision,maps=manifest['maps']))


def review(label):
    output=route.REPORTS/f'm01-west600-planting-{label}'
    evidence=west.read_json(output/'complete.json')
    command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n']
    for scene,inventory in evidence['inventory'].items():
        names=tuple(inventory['cameras'])
        inputs=[]
        for name in names:
            for mode in ('baseline','plants'):
                inputs.extend(('-i',str(output/f'{scene}-{name}-{mode}.png')))
        filters=[f'[{i}:v]scale=640:-2[x{i}]' for i in range(2*len(names))]
        filters.extend(f'[x{2*i}][x{2*i+1}]hstack[r{i}]' for i in range(len(names)))
        filters.append(''.join(f'[r{i}]' for i in range(len(names)))+f'vstack={len(names)}[grid]')
        subprocess.run([*command,*inputs,'-filter_complex',';'.join(filters),'-map','[grid]','-frames:v','1',
            '-update','1',str(output/f'{scene}-comparison.png')],check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('clone','run','review'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--port',type=int,default=8021)
    parser.add_argument('--refined',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]+',args.run):
        parser.error('Use a fresh simple output label')
    if args.action=='clone':
        clone()
    elif args.action=='review':
        review(args.run)
    else:
        run(args.run,args.port,args.refined)


if __name__=='__main__':
    main()
