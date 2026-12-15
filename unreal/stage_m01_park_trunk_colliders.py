"""Fit two short native capsules per coconut from the placed render mesh."""

import json
import math
from pathlib import Path

import unreal


TRUNK = 'M01 Palm Trunk Collision '
PLANT = 'M01 Park Planting Trial '
HEIGHTS = (-3., 12., 34., 63., 94., 124., 154., 184., 214., 244., 274., 299.)


def world_and_actors(pie):
    level = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if pie:
        world = level.get_game_world()
        return world, unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
    return level.get_editor_world(), editor.get_all_level_actors()


def contact(result):
    fields = result.to_dict() if result else {}
    return fields if fields.get('blocking_hit') else None


def trace(world, start, end, ignored, complex_mesh):
    return contact(unreal.SystemLibrary.line_trace_single(world, start, end,
        unreal.TraceTypeQuery.ECC_VISIBILITY, complex_mesh, ignored, unreal.DrawDebugTrace.NONE, True))


def slice_surface(world, actor, e, n, z, ignore):
    rows = []
    for i in range(-40, 41):
        offset = i * 5.
        for dx,dy in ((1.,0.),(0.,1.)):
            start = unreal.Vector(e-250.*dx+offset*dy, n-250.*dy+offset*dx, z)
            end = unreal.Vector(e+250.*dx+offset*dy, n+250.*dy+offset*dx, z)
            for a,b in ((start,end),(end,start)):
                result = trace(world,a,b,ignore,True)
                if result:
                    assert result['hit_actor']==actor
                    point=result['impact_point']
                    rows.append([point.x,point.y])
    if not rows:
        raise RuntimeError(f'No render-triangle trunk section at {z}, {actor.get_actor_label()}')
    x,y=zip(*rows)
    center=[(min(x)+max(x))/2.,(min(y)+max(y))/2.,z]
    radius=max(math.hypot(a-center[0],b-center[1]) for a,b in rows)
    if not 4.<radius<45. or min(max(x)-min(x),max(y)-min(y))<6.:
        raise RuntimeError(f'Trunk section unsuitable for tight collision at {center}: {radius}')
    return dict(center=center,radius_cm=radius,points=rows)


def fit(sections):
    start,end=sections[0]['center'],sections[-1]['center']
    dz=end[2]-start[2]
    required=[]
    for section in sections:
        along=(section['center'][2]-start[2])/dz
        x=start[0]+(end[0]-start[0])*along
        y=start[1]+(end[1]-start[1])*along
        required.append(max(math.hypot(a-x,b-y) for a,b in section['points']))
    radius=max(required)+1.5
    padding=max(radius-item['radius_cm'] for item in sections)
    if radius>46. or padding>19. or math.hypot(end[0]-start[0],end[1]-start[1])>.55*dz:
        raise RuntimeError(f'Trunk fit inflates or deviates too far from the measured bark: {radius}, {padding}')
    return dict(start_cm=start,end_cm=end,radius_cm=radius,max_radial_padding_cm=padding)


def fit_plant(world, actors, actor, row):
    component=actor.static_mesh_component
    ignored=[item for item in actors if item!=actor]
    actor.set_actor_enable_collision(True)
    component.set_collision_profile_name('BlockAll')
    component.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
    try:
        samples=[slice_surface(world,actor,row['east_m']*100.,-row['north_m']*100.,
            row['ground_m']*100.+height,ignored) for height in HEIGHTS]
    finally:
        component.set_collision_profile_name('NoCollision')
        actor.set_actor_enable_collision(False)
    return [fit(samples[:7]),fit(samples[6:])],samples


def apply_capsule(actor_api, label, plan):
    a,b=[unreal.Vector(*plan[key]) for key in ('start_cm','end_cm')]
    p=(a+b)*.5
    axis=b-a
    actor=actor_api.spawn_actor_from_class(unreal.TriggerCapsule,p,unreal.MathLibrary.make_rot_from_z(axis))
    actor.set_actor_label(label)
    shape=actor.get_component_by_class(unreal.CapsuleComponent)
    assert shape
    shape.set_collision_profile_name('BlockAll')
    shape.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
    shape.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    shape.set_editor_property('generate_overlap_events',False)
    shape.set_capsule_size(plan['radius_cm'],axis.length()/2.+plan['radius_cm'],True)
    actor.set_actor_hidden_in_game(True)
    return actor


def stage(project_dir, approved, output):
    assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path(project_dir).resolve()
    assert not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor()
    world, actors=world_and_actors(False)
    assert not any(actor.get_actor_label().startswith(TRUNK) for actor in actors)
    actor_api=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    result={}
    for row in approved['plants']:
        label=row['label']
        actor,=[item for item in actors if item.get_actor_label()==label]
        assert actor.static_mesh_component.get_editor_property('static_mesh').get_path_name()==row['asset']
        assert not actor.get_actor_enable_collision()
        if row['canopy_class']==1:
            segments,samples=fit_plant(world,actors,actor,row)
            tags=[]
            for index,part in enumerate(segments,1):
                tag=TRUNK+label.removeprefix(PLANT)+' '+str(index)
                apply_capsule(actor_api,tag,part)
                tags.append(tag)
            result[label]=dict(capsules=segments,tags=tags,render_slices=samples)
    assert len(result)==2
    with open(output,'x',encoding='utf-8') as handle:
        json.dump(result,handle,indent=2)


def profile_sweep(world, start, end, ignored, radius, half_height):
    return contact(unreal.SystemLibrary.capsule_trace_single_by_profile(world,start,end,radius,half_height,
        'Pawn',False,ignored,unreal.DrawDebugTrace.NONE,True))


def verify(project_dir, approved, installed, output, pie):
    assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==Path(project_dir).resolve()
    world,actors=world_and_actors(pie)
    by_label={actor.get_actor_label():actor for actor in actors}
    plants=[actor for actor in actors if actor.get_actor_label().startswith(PLANT)]
    trunks=[actor for actor in actors if actor.get_actor_label().startswith(TRUNK)]
    assert len(plants)==5 and len(trunks)==4
    static_found={}
    for row in approved['plants']:
        actor=by_label[row['label']]
        component=actor.static_mesh_component
        center,extent=actor.get_actor_bounds(False)
        hit=trace(world,unreal.Vector(row['east_m']*100.,-row['north_m']*100.,1200.),
            unreal.Vector(row['east_m']*100.,-row['north_m']*100.,-250.),trunks,True)
        assert hit and hit['hit_actor'].get_actor_label()==row['ground_actor'], row
        assert abs(hit['impact_point'].z/100.-row['ground_m'])<.001, row
        assert abs((center.z-extent.z)/100.-row['base_m'])<.001, row
        assert abs(2.*extent.z/100.-row['height_m'])<.001, row
        assert component.get_editor_property('static_mesh').get_path_name()==row['asset'], row
        assert not actor.get_actor_enable_collision() and component.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION
        static_found[row['label']]=row

    pawn=unreal.GameplayStatics.get_player_character(world,0) if pie else None
    if pie:
        assert pawn
    radius=pawn.capsule_component.get_scaled_capsule_radius() if pawn else 34.
    half_height=pawn.capsule_component.get_scaled_capsule_half_height() if pawn else 96.
    receipts={}
    for label,entry in installed.items():
        own=[by_label[tag] for tag in entry['tags']]
        ignored=[actor for actor in actors if actor not in own]
        checked=[]
        for actor,part in zip(own,entry['capsules']):
            shape=actor.get_component_by_class(unreal.CapsuleComponent)
            a,b=[unreal.Vector(*part[key]) for key in ('start_cm','end_cm')]
            midpoint=(a+b)*.5
            assert (actor.get_actor_location()-midpoint).length()<.1 and abs(shape.get_scaled_capsule_radius()-part['radius_cm'])<.1
            assert abs(shape.get_scaled_capsule_half_height()-((b-a).length()/2.+part['radius_cm']))<.1
            axis=b-a
            assert unreal.MathLibrary.dot_vector_vector(unreal.MathLibrary.get_up_vector(actor.get_actor_rotation()),
                axis*(1./axis.length()))>.9999
            assert shape.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)==unreal.CollisionResponseType.ECR_BLOCK
            assert shape.get_collision_enabled()==unreal.CollisionEnabled.QUERY_AND_PHYSICS
            assert not shape.get_editor_property('generate_overlap_events') and actor.get_editor_property('hidden')
            checked.append(actor.get_actor_label())
        ground=static_found[label]['ground_m']*100.
        center=unreal.Vector(*entry['capsules'][0]['start_cm'])
        center.z=ground+half_height+3.
        directions=[]
        for angle in (0.,math.pi/2.,math.pi,1.5*math.pi):
            d=unreal.Vector(math.cos(angle),math.sin(angle),0.)
            side=unreal.Vector(-d.y,d.x,0.)
            a,b=center+d*160.,center-d*160.
            result=profile_sweep(world,a,b,ignored,radius,half_height)
            assert result and result['hit_actor'] in own and not result['initial_overlap'], (label,angle)
            extent=max(unreal.MathLibrary.dot_vector_vector(unreal.Vector(*part[endpoint])-center,side)+part['radius_cm']
                for part in entry['capsules'] for endpoint in ('start_cm','end_cm'))
            offset=max(90.,extent+radius+12.)
            clear=profile_sweep(world,a+side*offset,b+side*offset,ignored,radius,half_height)
            assert not clear, (label,angle,'outer clearance')
            directions.append(dict(heading_deg=math.degrees(angle),distance_cm=result['distance'],
                hit=result['hit_actor'].get_actor_label(),offset_pass_cm=offset))
        receipts[label]=dict(verified_capsules=checked,approaches=directions)
    with open(output,'x',encoding='utf-8') as handle:
        json.dump(dict(plants=static_found,pawn_radius_cm=radius,pawn_half_height_cm=half_height,trunks=receipts),handle,indent=2)
