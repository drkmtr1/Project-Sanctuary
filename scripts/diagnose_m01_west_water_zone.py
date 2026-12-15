"""Attribute the west diagonal to terrain, foam, or the native water zone boundary."""

import argparse
from contextlib import contextmanager
import re
import time

import capture_m01_waterline_motion as motion
from check_m01_packaged_central_shore import POSES
from check_m01_pale_carbonate_sand import fixed_camera
from diagnose_m01_e462_pale_strip import hide as hide_surface, hide_water
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_varied_swash import OCEAN, OUTPUT, TARGET, asset_hashes, central, guard, route


PHASE = 20.
STILL_WATER = .825
STOCK = '/Water/Materials/WaterSurface/Water_Material_Ocean.Water_Material_Ocean'
WEST_BED = 'Combined shoreline replacement'
ORIGINAL_BOUNDS = (-120.,1320.,-552.,360.)
SHIFTED_BOUNDS = (-168.,1320.,-552.,360.)


ZONE = '''
import json, unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
assert w
zone, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterZone)
ocean, = unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
body = ocean.get_water_body_component()
mesh = zone.get_editor_property('water_mesh')

def xyz(value):
    return [value.x,value.y,value.z]

def xy(value):
    return [value.x,value.y]

def settings():
    pos=zone.get_actor_location()
    ext=zone.get_editor_property('zone_extent')
    far=mesh.get_editor_property('far_distance_material')
    mat=body.get_water_material()
    center, radius, _=unreal.SystemLibrary.get_component_bounds(body)
    wave=ocean.get_editor_property('water_waves')
    return dict(center=xyz(pos),extent=xy(ext),
        world_bounds_m=[(pos.x-ext.x*.5)/100.,(pos.x+ext.x*.5)/100.,
                        (-pos.y-ext.y*.5)/100.,(-pos.y+ext.y*.5)/100.],
        tile_cm=mesh.get_editor_property('tile_size'),far_material=far.get_path_name() if far else None,
        far_extent_cm=mesh.get_editor_property('far_distance_mesh_extent'),
        resolution=xy(zone.get_editor_property('render_target_resolution')),
        local_tessellation=zone.get_editor_property('enable_local_only_tessellation'),
        ocean_extent=xy(body.get_editor_property('ocean_extents')),ocean_render_center=xy(center),
        ocean_render_half_extent=xy(radius),
        ocean_position=xyz(ocean.get_actor_location()),
        ocean_material=mat.get_path_name() if mat else None,
        wave_asset=wave.get_path_name() if wave else None,
        collision=[str(body.get_collision_enabled()),ocean.get_actor_enable_collision(),
                   xy(body.get_editor_property('collision_extents'))])
'''


def snapshot_zone(editor,path):
    editor.python(ZONE+f'''
with open({str(path)!r},'x',encoding='utf-8') as stream:
    json.dump(settings(),stream,indent=2)
''')
    return read_json(path)


def pose(editor,name):
    scene,east,north,z,heading,pitch=POSES[name]
    fixed_camera(editor,dict(E=east,N=north,feet=z-.96,grid_heading_deg=heading),pitch)
    return scene,east,north,heading,pitch


def set_wave(editor,phase):
    editor.python(f'''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}')
ocean,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.WaterBodyOcean)
mid=ocean.get_water_body_component().get_water_material_instance()
if mid and ocean.get_water_body_component().get_water_material().get_path_name()=={OCEAN!r}:
    mid.set_scalar_parameter_value('M01SwashClock',3.92)
    mid.set_scalar_parameter_value('M01SwashLive',{float(phase<0.)})
''')


def frame(editor,output,name,view,phase=PHASE):
    set_wave(editor,phase)
    time.sleep(1.7)
    evidence=motion.snapshot(editor,output/f'{name}-pose.json',view,phase)
    capture=motion.capture(editor,evidence['world_path'],output/f'{name}.png')
    return dict(snapshot=evidence,frame=capture)


@contextmanager
def control(editor,mode):
    editor.python(ZONE+f'''
unreal._m01_west_water_control=(body,mesh,body.get_water_material(),mesh.get_editor_property('far_distance_material'))
if {mode!r}=='stock':
    body.set_water_material(unreal._m01_west_stock)
    assert body.get_water_material()==unreal._m01_west_stock
else:
    mesh.set_editor_property('far_distance_material',None)
    assert mesh.get_editor_property('far_distance_material') is None
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
body,mesh,original,far=unreal._m01_west_water_control
if body.get_water_material()!=original:
    body.set_water_material(original)
if mesh.get_editor_property('far_distance_material')!=far:
    mesh.set_editor_property('far_distance_material',far)
del unreal._m01_west_water_control
''')


def read_projection(editor,output):
    points=[(east,north) for north in (188.,189.,190.,191.,193.,196.,200.,204.,208.,216.,226.)
            for east in (-121.,-120.35,-120.1,-120.,-119.9,-119.65,-119.)]
    editor.python(ZONE+f'''
pc=unreal.GameplayStatics.get_player_controller(w,0)
pawn=unreal.GameplayStatics.get_player_character(w,0)
rows=[]
for e,n in {points!r}:
    pos=unreal.Vector(e*100.,-n*100.,{STILL_WATER*100.})
    projected=pc.project_world_location_to_screen(pos)
    ray=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(pos.x,pos.y,600.),
        unreal.Vector(pos.x,pos.y,-500.),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[pawn],unreal.DrawDebugTrace.NONE,True)
    hit=ray.to_dict()
    rows.append(dict(E=e,N=n,screen=xy(projected) if projected else None,
        hit=(dict(actor=hit['hit_actor'].get_actor_label(),position=xyz(hit['location']),
             normal=xyz(hit['impact_normal'])) if hit['blocking_hit'] else None)))
with open({str(output)!r},'x',encoding='utf-8') as stream:
    json.dump(dict(size=pc.get_viewport_size(),samples=rows),stream,indent=2)
''')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True)
    parser.add_argument('--port',type=int,default=8021)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple run label')
    guard()
    saved=read_json(OUTPUT/'reopen.json')
    original=central.files(TARGET)
    if hashes(TARGET)!=saved['maps'] or asset_hashes()!=saved['assets']:
        raise RuntimeError('Expected the exact saved Varied project')
    output=route.REPORTS/f'm01-west-water-zone-{args.run}'
    output.mkdir()
    editor=motion.Editor(TARGET/'Sanctuary.uproject',args.port)
    frames={}
    try:
        editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
unreal._m01_west_stock=assets.load_asset({STOCK!r})
assert unreal._m01_west_stock
''')
        with motion.play(editor,'day'):
            view=pose(editor,'west-guide-day')
            frames['baseline']=frame(editor,output,'baseline',view)
            before=snapshot_zone(editor,output/'original-zone.json')
            if (before['world_bounds_m']!=list(ORIGINAL_BOUNDS) or before['tile_cm']!=2400.
                    or before['ocean_material']!=OCEAN or not before['far_material']):
                raise RuntimeError(f'Unexpected native water zone or far material: {before}')
            read_projection(editor,output/'screen-ground-projection.json')
            with control(editor,'stock'):
                frames['stock-ocean']=frame(editor,output,'stock-ocean',view)
            with hide_surface(editor,WEST_BED):
                frames['without-bed']=frame(editor,output,'without-bed',view)
            with hide_water(editor):
                frames['without-water']=frame(editor,output,'without-water',view)
            with control(editor,'far-off'):
                frames['without-far']=frame(editor,output,'without-far',view)
            after=snapshot_zone(editor,output/'restored-zone.json')
            if before!=after:
                raise RuntimeError('The native water zone settings did not restore after the controls')
            frames['restored']=frame(editor,output,'restored',view)
    finally:
        if central.files(TARGET)!=original:
            raise RuntimeError('The no-save experiment altered a protected project file')
        guard()
    write_json(output/'complete.json',dict(editor=editor.identity,frames=frames,maps=saved['maps']))


if __name__=='__main__':
    main()
