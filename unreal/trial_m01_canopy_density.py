"""Install temporary source-conditioned park plants and verify native trunk contacts."""

import json
import math
from pathlib import Path
import runpy

import unreal


ROOT=Path(__file__).resolve().parents[1]
TRUNKS=runpy.run_path(str(ROOT/'unreal/stage_m01_park_trunk_colliders.py'))
PLANT='M01 Canopy Density Plant '
COLLIDER='M01 Canopy Density Trunk '
ASSETS={
    'tree':('/Game/ThirdPartyLocal/PolyHaven/IslandTree01/SM_IslandTree01',
            '/Game/ThirdPartyLocal/PolyHaven/IslandTree02/SM_IslandTree02'),
    'scrub':('/Game/ThirdPartyLocal/PolyHaven/Searsia/SM_a','/Game/ThirdPartyLocal/PolyHaven/Searsia/SM_b'),
}
GROUND={'SM_Beach_5m_Cutout','SM_Shore_1m_Provisional','NOAA background 10m - provisional missing cells'}


def require_project(project,pie):
    assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path(project).resolve()
    assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()==pie


def surface(world, x, y):
    hit=TRUNKS['trace'](world,unreal.Vector(x,y,1350.),unreal.Vector(x,y,-250.),[],True)
    if hit and hit['hit_actor'].get_actor_label() in GROUND:
        return hit
    return None


def eyes(view):
    e,n,feet,_,_=view
    return unreal.Vector(e*100.,-n*100.,(feet+1.65369)*100.)


def visual(world,point,view):
    eye=eyes(view)
    vector=point-eye
    bearing=math.degrees(math.atan2(vector.x,-vector.y))%360.
    altitude=math.degrees(math.atan2(vector.z,math.hypot(vector.x,vector.y)))
    if abs((bearing-view[3]+180.)%360.-180.)>37. or abs(altitude-view[4])>23.:
        return False
    return TRUNKS['trace'](world,eye,point,[],True) is None


def fit_lower_trunk(world,actor,x,y,ground):
    component=actor.static_mesh_component
    _,actors=TRUNKS['world_and_actors'](False)
    ignore=[item for item in actors if item!=actor]
    actor.set_actor_enable_collision(True)
    component.set_collision_profile_name('BlockAll')
    component.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
    runs=[]
    sections=[]
    try:
        for height in (9.,26.,47.,68.,90.):
            try:
                section=TRUNKS['slice_surface'](world,actor,x,y,ground+height,ignore)
            except RuntimeError:
                runs.append(sections)
                sections=[]
            else:
                sections.append(section)
    finally:
        component.set_collision_profile_name('NoCollision')
        actor.set_actor_enable_collision(False)
    runs.append(sections)
    best=[]
    for sequence in runs:
        for i in range(len(sequence)-1):
            for stop in range(i+2,len(sequence)+1):
                try:
                    candidate=TRUNKS['fit'](sequence[i:stop])
                except RuntimeError:
                    continue
                base=candidate['start_cm'][2]-candidate['radius_cm']-ground
                top=candidate['end_cm'][2]+candidate['radius_cm']-ground
                if base<=12. and 60.<=top<=135.:
                    candidate.update(sample_top_above_ground_cm=sequence[stop-1]['center'][2]-ground,
                        actual_collider_top_cm=top,sections=stop-i)
                    best.append(candidate)
    if best:
        return max(best,key=lambda row:(row['sections'],-row['max_radial_padding_cm']))
    return None


def place(api,world,kind,band,item,view,size,slot,mesh,refined):
    x,y=item['east_m']*100.,-item['north_m']*100.
    sampled=[surface(world,x+dx,y+dy) for dx,dy in ((0.,0.),(50.,0.),(-50.,0.),(0.,50.),(0.,-50.))]
    if any(hit is None or hit['impact_point'].z<125. or hit['impact_normal'].z<.88 for hit in sampled):
        return None,'ground support'
    heights=[hit['impact_point'].z for hit in sampled]
    if max(heights)-min(heights)>36.:
        return None,'ground grade'
    ground=heights[0]
    tag=f'{band} {kind} {slot}'
    actor=api.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(x,y,ground),
        unreal.Rotator(pitch=0.,yaw=item['yaw'],roll=0.))
    actor.set_actor_label(PLANT+tag)
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.static_mesh_component.set_collision_profile_name('NoCollision')
    actor.set_actor_enable_collision(False)
    s=item['scale']
    actor.set_actor_scale3d(unreal.Vector(s,s,(.74 if kind=='scrub' else 1.)*s))
    center,extent=actor.get_actor_bounds(False)
    spawn=actor.get_actor_location()
    radius=math.hypot(abs(center.x-x)+extent.x,abs(center.y-y)+extent.y)/100.
    if radius>size or item['route_center_m']-radius<11. or item['boundary_center_m']-radius<2.:
        api.destroy_actor(actor)
        return None,'footprint clearance'
    stem=8. if kind=='tree' else 6.
    spawn.z+=ground-(center.z-extent.z)-stem
    actor.set_actor_location(spawn,False,True)
    center,extent=actor.get_actor_bounds(False)
    height=extent.z*2./100.
    aim=unreal.Vector(center.x,center.y,ground+extent.z*(1.35 if kind=='tree' else 1.5))
    seen=visual(world,aim,view)
    if seen and kind=='tree' and refined:
        axis=center-eyes(view)
        lateral=unreal.Vector(-axis.y,axis.x,0.)
        lateral=lateral*(.32*min(extent.x,extent.y)/lateral.length())
        crown=[unreal.Vector(center.x,center.y,ground+2.*extent.z*level)+lateral*across
            for level in (.52,.68,.84) for across in (-1.,0.,1.)]
        seen=sum(visual(world,point,view) for point in crown)>=6
    if not seen:
        api.destroy_actor(actor)
        return None,'dune sightline'
    fitted=fit_lower_trunk(world,actor,x,y,ground) if kind=='tree' else None
    trunk=None
    if kind=='tree':
        if not fitted:
            api.destroy_actor(actor)
            return None,'isolated trunk fit'
        trunk=COLLIDER+tag
        TRUNKS['apply_capsule'](api,trunk,fitted)
    assert abs((center.z-extent.z)-(ground-stem))<.11 and not actor.get_actor_enable_collision()
    return dict(label=PLANT+tag,kind=kind,band=band,asset=mesh.get_path_name(),
        e=item['east_m'],n=item['north_m'],ground_m=ground/100.,base_m=(center.z-extent.z)/100.,
        radius_m=radius,height_m=height,route_clearance_m=item['route_center_m']-radius,
        park_clearance_m=item['boundary_center_m']-radius,source_class=item['canopy_class'],
        fraction_classed=item['footprint_class_fraction'],ground_actor=sampled[0]['hit_actor'].get_actor_label(),
        trunk=trunk,fit=fitted),None


def distance(row,e,n):
    return math.hypot(e-row['e'],n-row['n'])


def install(project,plan_path,views,output,refined=False):
    require_project(project,False)
    world,actors=TRUNKS['world_and_actors'](False)
    assert not any(actor.get_actor_label().startswith((PLANT,COLLIDER)) for actor in actors)
    api=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    mesh={kind:[assets.load_asset(path) for path in sequence] for kind,sequence in ASSETS.items()}
    assert all(asset for sequence in mesh.values() for asset in sequence)
    plan=json.loads(Path(plan_path).read_text(encoding='utf-8'))
    accepted=[]
    failures={}
    scores={}
    for band in ('north','central','south'):
        local=[]
        for kind,wanted in (('tree',2),('scrub',3)):
            count=0
            for item in plan['candidates'][kind][band]:
                e,n=item['east_m'],item['north_m']
                if any(distance(entry,e,n)<(7. if kind==entry['kind']=='tree' else 2.8) for entry in accepted):
                    continue
                trees=[entry for entry in local if entry['kind']=='tree']
                if trees and min(distance(entry,e,n) for entry in trees)>(29. if kind=='tree' else 18.):
                    continue
                if kind=='scrub' and not trees:
                    break
                shrubs=[entry for entry in local if entry['kind']=='scrub']
                if refined and kind=='scrub' and len(shrubs)==2:
                    a,b=shrubs
                    dx,dy=b['e']-a['e'],b['n']-a['n']
                    separation=abs((e-a['e'])*dy-(n-a['n'])*dx)/math.hypot(dx,dy)
                    if separation<1.:
                        continue
                variant=(item['variant']+count)%2
                if refined and kind=='tree' and trees:
                    variant=0 if trees[0]['asset']==mesh[kind][1].get_path_name() else 1
                result,why=place(api,world,kind,band,item,views[band],plan['assumed_horizontal_footprint_m'][kind],
                    count+1,mesh[kind][variant],refined)
                if not result:
                    failures[why]=failures.get(why,0)+1
                    continue
                local.append(result)
                accepted.append(result)
                count+=1
                if count==wanted:
                    break
        scores[band]=sum((entry['radius_m']/distance(entry,*views[band][:2]))**2 for entry in local)
    count=sum(row['kind']=='tree' for row in accepted)
    if count<3 or len({row['band'] for row in accepted if row['kind']=='tree'})<2:
        raise RuntimeError(f'Insufficient accepted crown and lower bark support: {count}, {failures}')
    with open(output,'x',encoding='utf-8') as stream:
        json.dump(dict(plants=accepted,projected_density=scores,filtered_native_candidates=failures),stream,indent=2)


def remove(project):
    require_project(project,False)
    api=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in api.get_all_level_actors():
        if actor.get_actor_label().startswith((PLANT,COLLIDER)):
            assert api.destroy_actor(actor)


def show(project,enabled):
    require_project(project,True)
    _,actors=TRUNKS['world_and_actors'](True)
    for actor in actors:
        label=actor.get_actor_label()
        if label.startswith(PLANT):
            actor.set_actor_hidden_in_game(not enabled)
        elif label.startswith(COLLIDER):
            actor.set_actor_enable_collision(enabled)


def verify(project,inventory_path,output):
    require_project(project,True)
    world,actors=TRUNKS['world_and_actors'](True)
    pawn=unreal.GameplayStatics.get_player_character(world,0)
    assert pawn
    radius=pawn.capsule_component.get_scaled_capsule_radius()
    half=pawn.capsule_component.get_scaled_capsule_half_height()
    found={actor.get_actor_label():actor for actor in actors if actor.get_actor_label().startswith((PLANT,COLLIDER))}
    rows=json.loads(Path(inventory_path).read_text(encoding='utf-8'))['plants']
    expected={row['label'] for row in rows}|{row['trunk'] for row in rows if row['trunk']}
    assert set(found)==expected
    receipts={}
    for row in rows:
        actor=found[row['label']]
        assert not actor.get_actor_enable_collision()
        center,extent=actor.get_actor_bounds(False)
        assert abs((center.z-extent.z)/100.-row['base_m'])<.001
        if not row['trunk']:
            continue
        trunk=found[row['trunk']]
        shape=trunk.get_component_by_class(unreal.CapsuleComponent)
        assert shape.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)==unreal.CollisionResponseType.ECR_BLOCK
        part=row['fit']
        assert abs(shape.get_scaled_capsule_radius()-part['radius_cm'])<.1
        a,b=(unreal.Vector(*part[k]) for k in ('start_cm','end_cm'))
        center=(a+b)*.5
        center.z=row['ground_m']*100.+half+3.
        ignored=[other for other in actors if other!=trunk]
        approach=[]
        for direction in ((1.,0.),(0.,1.),(-1.,0.),(0.,-1.)):
            d=unreal.Vector(*direction,0.)
            right=unreal.Vector(-d.y,d.x,0.)
            start,end=center+d*160.,center-d*160.
            found_hit=TRUNKS['profile_sweep'](world,start,end,ignored,radius,half)
            assert found_hit and found_hit['hit_actor']==trunk and not found_hit['initial_overlap'], (row,direction)
            offset=max(90.,max(unreal.MathLibrary.dot_vector_vector(p-center,right) for p in (a,b))+part['radius_cm']+radius+12.)
            assert TRUNKS['profile_sweep'](world,start+right*offset,end+right*offset,ignored,radius,half) is None
            approach.append(dict(direction=direction,hit_distance_cm=found_hit['distance'],clear_offset_cm=offset))
        receipts[row['label']]=approach
    with open(output,'x',encoding='utf-8') as stream:
        json.dump(dict(native_pawn_radius_cm=radius,native_pawn_half_height_cm=half,approaches=receipts),stream,indent=2)
