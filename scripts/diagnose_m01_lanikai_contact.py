"""Isolate Lanikai near-water darkness with matched native render controls."""

import argparse
from contextlib import contextmanager
import re
import time

import capture_m01_waterline_motion as motion
from check_m01_dry_wedge_lighting import read_image
from check_m01_ocean_optics import camera_plan, OCEAN, place
from check_m01_west_near_water_trial import play_current
from diagnose_m01_e462_pale_strip import hide, hide_water
from diagnose_m01_northwest_black_shore import sun_shadow_off
from diagnose_m01_west_water_zone import snapshot_zone
from fall_recovery_trial import Editor
from stage_m01_ocean_optics import REPORT as OPTICS, ROOT, TARGET, northwest


REPORT = ROOT / 'reports/local/m01-lanikai-contact'
PHASES = (6., 20., 33.)
STOCK = '/Water/Materials/WaterSurface/Water_Material_Ocean.Water_Material_Ocean'
SURFACES = {'without-bed': 'CUDEM seabed - provisional', 'without-replacement': 'Combined shoreline replacement',
            'without-land': 'SM_Lanikai_1m_Provisional'}
CVARS = {'reflections-off': ('r.Water.SingleLayer.Reflection', 0),
         'capture-reflections': ('r.Water.SingleLayer.Reflection', 2),
         'water-df-shadow-off': ('r.Water.SingleLayer.DistanceFieldShadow', 0)}


@contextmanager
def cvar(editor, variable, setting):
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
name={variable!r}
unreal._lanikai_saved_cvar=unreal.SystemLibrary.get_console_variable_int_value(name)
unreal.SystemLibrary.execute_console_command(w,name+' '+str({setting}))
assert unreal.SystemLibrary.get_console_variable_int_value(name)=={setting}
''')
    try:
        yield
    finally:
        editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
name={variable!r}
old=unreal._lanikai_saved_cvar
unreal.SystemLibrary.execute_console_command(w,name+' '+str(old))
assert unreal.SystemLibrary.get_console_variable_int_value(name)==old
del unreal._lanikai_saved_cvar
''')


@contextmanager
def stock(editor):
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ocean,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
body=ocean.get_water_body_component()
old=body.get_water_material()
assert old.get_path_name()=={OCEAN!r}
unreal._lanikai_stock_restore=(body,old)
body.set_water_material(unreal.load_asset({STOCK!r}))
assert body.get_water_material().get_path_name()=={STOCK!r}
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
body,old=unreal._lanikai_stock_restore
body.set_water_material(old)
assert body.get_water_material()==old
del unreal._lanikai_stock_restore
''')


def fixed_phase(editor, phase):
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}')
ocean,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
mid=ocean.get_water_body_component().get_water_material_instance()
if ocean.get_water_body_component().get_water_material().get_path_name()=={OCEAN!r}:
    mid.set_scalar_parameter_value('M01SwashClock',3.92)
    mid.set_scalar_parameter_value('M01SwashLive',0.)
''')


def capture(editor, output, tag, view, phase=20.):
    fixed_phase(editor, phase)
    time.sleep(1.7)
    pose = motion.snapshot(editor, output / f'{tag}-pose.json', view, phase)
    frame = motion.capture(editor, pose['world_path'], output / f'{tag}.png')
    return {'pose': pose, 'frame': frame}


def trace(editor, output, frame, targeted=()):
    rgb = read_image(frame)
    height, width = rgb.shape[:2]
    # Use the darkest pixel in each box crossing the photographed contact and its offshore neighbor.
    rows = []
    for u in (.06,.14,.22,.30,.38,.46,.54,.62,.70,.78,.86,.94):
        edge = .82 - u*.30
        for name, v in (('offshore', edge-.095), ('contact', edge-.025), ('wash', edge+.025)):
            x, y = round(u*width), round(v*height)
            block = rgb[y-4:y+4,x-7:x+7]
            luma = block @ [.2126,.7152,.0722]
            cy,cx = divmod(int(luma.argmin()), luma.shape[1])
            rows.append((name, (x-7+cx+.5)/width, (y-4+cy+.5)/height, float(luma[cy,cx])))
    for name,u,v in targeted:
        rgb_at_pixel = rgb[int(v*height),int(u*width)]
        rows.append((name,u,v,float(rgb_at_pixel @ [.2126,.7152,.0722])))
    editor.python(f'''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
pc=unreal.GameplayStatics.get_player_controller(w,0)
p=unreal.GameplayStatics.get_player_character(w,0)
width,height=pc.get_viewport_size()
assert width>0 and height>0
def xyz(v):
    return [v.x/100.,-v.y/100.,v.z/100.]
def ray(origin,end):
    ignore=[p]
    hits=[]
    for _ in range(4):
        r=unreal.SystemLibrary.line_trace_single(w,origin,end,unreal.TraceTypeQuery.ECC_VISIBILITY,True,
            ignore,unreal.DrawDebugTrace.NONE,True)
        h=r.to_dict() if r else {{}}
        if not h.get('blocking_hit'):
            break
        a,c=h['hit_actor'],h['hit_component']
        ignore.append(a)
        mesh=c.get_editor_property('static_mesh') if isinstance(c,unreal.StaticMeshComponent) else None
        mat=c.get_material(0) if mesh else None
        hits.append(dict(actor=a.get_actor_label(), mesh=mesh.get_path_name() if mesh else None,
            material=mat.get_path_name() if mat else None, position=xyz(h['location']), normal=xyz(h['impact_normal'])))
    return hits
results=[]
for role,u,v,luma in {rows!r}:
    origin,direction=pc.deproject_screen_position_to_world(u*width,v*height)
    t=(82.5-origin.z)/direction.z if abs(direction.z)>1e-6 else -1.
    plane=origin+direction*t if t>0. else None
    hits=ray(origin,origin+direction*170000.)
    vertical=ray(plane+unreal.Vector(0.,0.,1600.),plane-unreal.Vector(0.,0.,3000.)) if plane else []
    results.append(dict(region=role,uv=(u,v),luma=luma,ray_origin=xyz(origin),ray_direction=[direction.x,-direction.y,direction.z],
        still_water_point=xyz(plane) if plane else None,unrefracted_hits=hits,vertical_hits=vertical))
surface=[]
for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.StaticMeshActor):
    c=a.static_mesh_component
    label=a.get_actor_label()
    if label in {list(SURFACES.values())!r} or 'Lanikai' in label or 'Ocean plane' in label or 'Moku' in label:
        mesh=c.get_editor_property('static_mesh')
        mat=c.get_material(0) if mesh else None
        surface.append(dict(label=label,mesh=mesh.get_path_name() if mesh else None,
            material=mat.get_path_name() if mat else None,location=xyz(c.get_world_location()),
            visible=c.get_editor_property('visible'),hidden=c.get_editor_property('hidden_in_game'),
            collision=str(c.get_collision_enabled()),shadow=c.get_editor_property('cast_shadow')))
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(viewport=(width,height),rays=results,surfaces=surface),stream,indent=2)
''')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8024)
    parser.add_argument('--run', default='matched-radeon')
    parser.add_argument('--scene', action='append', choices=('day','morning'))
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.run):
        parser.error('Use a fresh simple report label')
    original = northwest.west.read_json(OPTICS / 'clone.json')
    if northwest.stage.central.files(TARGET) != original['content_and_config']:
        raise RuntimeError('The diagnostic must use the exact original Northwest project copy')
    output = REPORT / args.run
    output.mkdir()
    editor = Editor(TARGET / 'Sanctuary.uproject', args.port)
    results = {}
    for scene in tuple(dict.fromkeys(args.scene or ('day','morning'))):
        northwest.stage.ready(lambda: northwest.stage.route.load(editor, scene))
        with play_current(editor):
            view = place(editor, scene, 'baseline', camera_plan()['lanikai'])
            old = snapshot_zone(editor, output / f'{scene}-zone-before.json')
            names = {f'baseline-{int(phase)}':capture(editor, output, f'{scene}-baseline-{int(phase)}', view, phase)
                     for phase in PHASES}
            trace(editor, output / f'{scene}-rays.json', output / f'{scene}-baseline-20.png')
            controls = {name:cvar(editor, *values) for name,values in CVARS.items()}
            controls.update({'sun-shadow-off':sun_shadow_off(editor), 'water-mesh-off':hide_water(editor),
                             'stock-ocean':stock(editor)})
            controls.update({name:hide(editor,label) for name,label in SURFACES.items()})
            for name, control in controls.items():
                with control:
                    names[name] = capture(editor, output, f'{scene}-{name}', view)
            names['restored'] = capture(editor, output, f'{scene}-restored', view)
            expected = names['baseline-20']
            if old != snapshot_zone(editor, output / f'{scene}-zone-restored.json') or any(
                    max(abs(x-y) for x,y in zip(expected['pose']['camera'], item['pose']['camera'])) > .004
                    or item['frame']['dimensions_px'] != expected['frame']['dimensions_px'] for item in names.values()):
                raise RuntimeError('A diagnostic camera moved or water state was not restored')
            results[scene] = names
            print(scene, 'matched Lanikai controls and ray samples complete',flush=True)
    if northwest.stage.central.files(TARGET) != original['content_and_config']:
        raise RuntimeError('A saved package changed during diagnostic controls')
    northwest.west.write_json(output / 'complete.json', {'editor': editor.identity, 'maps': original['maps'], 'results':results})


if __name__ == '__main__':
    main()
