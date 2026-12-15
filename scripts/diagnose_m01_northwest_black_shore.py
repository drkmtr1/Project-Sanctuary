"""Find the cause of the inherited northwest black shoreline patches."""

import argparse
from contextlib import contextmanager
import re
from unittest.mock import patch

import diagnose_m01_e410_offshore_band as offshore
from check_m01_pale_carbonate_sand import fixed_camera
from diagnose_m01_e462_pale_strip import hide, hide_water
from diagnose_m01_west_water_zone import STOCK, control, frame, snapshot_zone
import stage_m01_e410_submerged_bed as saved


ROOT = saved.ROOT
SOURCE = saved.TARGET
TARGET = ROOT/'.local/E410NorthwestBlackQA'
OUTPUT = saved.route.REPORTS/'m01-northwest-black-shore'
SCENES = ('day','morning')
PHASES = (7.,20.,33.)
PHASE = 20.
SURFACES = {
    'coarse-off':'SM_Beach_5m_Cutout',
    'background-off':'NOAA background 10m - provisional missing cells',
    'bed-off':offshore.BED,
    'apron-off':offshore.corner.PATCH,
    'submerged-off':offshore.PATCH,
    'legacy-off':offshore.LEGACY,
}
PLOT_PIXELS = [(u,v) for u in (.13,.14,.15,.155,.16,.165,.175,.19,.20,.22,.25,.30,.36,.42)
               for v in (.302,.31,.32,.33,.34,.345,.35,.355,.36,.365,.375,.39,.41,.445)]


def clone():
    with patch.multiple(offshore,SOURCE=SOURCE,TARGET=TARGET,OUTPUT=OUTPUT,saved=saved):
        offshore.clone()


def guard():
    with patch.multiple(offshore,SOURCE=SOURCE,TARGET=TARGET,OUTPUT=OUTPUT,saved=saved):
        return offshore.guard()


@contextmanager
def sun_shadow_off(editor):
    editor.python('''
import unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
sun,=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.DirectionalLight)
c=sun.get_component_by_class(unreal.DirectionalLightComponent)
unreal._nw_sun_shadow=(c,c.get_editor_property('cast_shadows'))
c.set_cast_shadows(False)
assert not c.get_editor_property('cast_shadows')
''')
    try:
        yield
    finally:
        editor.python('''
import unreal
c,original=unreal._nw_sun_shadow
c.set_cast_shadows(original)
assert c.get_editor_property('cast_shadows')==original
del unreal._nw_sun_shadow
''')


def run_controls(port,label,scenes):
    originals=guard()
    out=OUTPUT/label
    out.mkdir()
    corner=offshore.corner
    editor=corner.surf.central.root.reduced.density.motion.Editor(TARGET/'Sanctuary.uproject',port)
    plans=saved.west.read_json(saved.OUTPUT/'reopen.json')['results']
    report={}
    corner.ready(lambda:editor.python(f'''
import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
unreal._m01_west_stock=assets.load_asset({STOCK!r})
assert unreal._m01_west_stock
'''))
    for scene in scenes:
        corner.ready(lambda:saved.route.load(editor,scene))
        with corner.play_current(editor):
            e,n,z,heading,pitch=plans[scene]['poses']['black-control']
            fixed_camera(editor,dict(E=e,N=n,feet=z-.96,grid_heading_deg=heading),pitch)
            view=(scene,e,n,heading,pitch)
            water=snapshot_zone(editor,out/f'{scene}-water-before.json')
            captures={f'baseline-{int(phase)}':frame(editor,out,f'{scene}-baseline-{int(phase)}',view,phase)
                      for phase in PHASES}
            with patch.multiple(corner, PIXELS=PLOT_PIXELS, PROFILE=[]):
                corner.trace(editor,out/f'{scene}-rays.json')
            for name, label in SURFACES.items():
                with hide(editor,label):
                    captures[name]=frame(editor,out,f'{scene}-{name}',view,PHASE)
            with hide_water(editor):
                captures['native-off']=frame(editor,out,f'{scene}-native-off',view,PHASE)
                with hide(editor,offshore.LEGACY):
                    captures['all-water-off']=frame(editor,out,f'{scene}-all-water-off',view,PHASE)
            with sun_shadow_off(editor):
                captures['sun-shadow-off']=frame(editor,out,f'{scene}-sun-shadow-off',view,PHASE)
            with control(editor,'stock'):
                captures['stock-ocean']=frame(editor,out,f'{scene}-stock-ocean',view,PHASE)
            captures['restored']=frame(editor,out,f'{scene}-restored',view,PHASE)
            if water!=snapshot_zone(editor,out/f'{scene}-water-restored.json'):
                raise RuntimeError('A control changed native water state')
            camera=captures['baseline-20']['snapshot']['camera']
            shape=captures['baseline-20']['frame']['dimensions_px']
            if any(max(abs(a-b) for a,b in zip(capture['snapshot']['camera'],camera))>.004
                   or capture['frame']['dimensions_px']!=shape for capture in captures.values()):
                raise RuntimeError('A matched camera or viewport moved')
            report[scene]=captures
            print(scene,'matched northwest controls passed',flush=True)
    guard()
    saved.west.write_json(out/'complete.json',dict(editor=editor.identity,maps=originals['maps'],controls=report))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('clone','controls'))
    parser.add_argument('--port',type=int,default=8021)
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--scene',choices=SCENES)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple local report label')
    if args.action=='clone':
        clone()
    else:
        run_controls(args.port,args.run,(args.scene,) if args.scene else SCENES)
