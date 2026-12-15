"""Confirm the reflected object and test Lumen water denoising at two shore views."""

import argparse
import re
import time

from check_m01_ocean_optics import camera_plan, place
from check_m01_west_near_water_trial import play_current
from diagnose_m01_e462_pale_strip import hide
from diagnose_m01_lanikai_contact import REPORT, OPTICS, TARGET, capture, cvar, northwest, trace
from fall_recovery_trial import Editor


ISLANDS = 'Mokulua CUDEM - provisional MSL datum'
DENOISE = 'r.Water.SingleLayer.Reflection.Denoising'
REFLECTION = 'r.Water.SingleLayer.Reflection'
TARGET_PIXELS = (
    ('center-reflection',.475,.657), ('center-reflection',.502,.656), ('center-reflection',.529,.657),
    ('brown-wash',.10,.822), ('brown-wash',.19,.793), ('brown-wash',.405,.709),
    ('brown-wash',.675,.626), ('brown-wash',.73,.609),
    ('adjacent-water',.475,.636), ('adjacent-water',.675,.60),
)


def run_view(editor, output, scene, site, plan):
    view = place(editor, scene, 'baseline', plan[site])
    tag = f'{scene}-{site}'
    results = {'baseline':capture(editor, output, f'{tag}-baseline', view)}
    if site == 'lanikai':
        trace(editor, output / f'{tag}-rays.json', output / f'{tag}-baseline.png', TARGET_PIXELS)
        with hide(editor, ISLANDS):
            time.sleep(2.)
            results['without-islands'] = capture(editor, output, f'{tag}-without-islands', view)
    else:
        with cvar(editor, REFLECTION, 2):
            results['capture-only'] = capture(editor, output, f'{tag}-capture-only', view)
    with cvar(editor,DENOISE,1):
        results['denoiser'] = capture(editor, output, f'{tag}-denoiser', view)
    results['restored'] = capture(editor, output, f'{tag}-restored', view)
    original = results['baseline']
    if any(original['pose']['waves'] != row['pose']['waves']
           or max(abs(a-b) for a,b in zip(original['pose']['camera'],row['pose']['camera']))>.004
           or original['frame']['dimensions_px']!=row['frame']['dimensions_px'] for row in results.values()):
        raise RuntimeError('A matched reflection camera or wave setting moved')
    print(tag,'reflection controls complete',flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8024)
    parser.add_argument('--run', default='reflection-radeon')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple report label')
    expect = northwest.west.read_json(OPTICS/'clone.json')['content_and_config']
    if northwest.stage.central.files(TARGET)!=expect:
        raise RuntimeError('The native comparison requires the untouched isolated scene')
    output=REPORT/args.run
    output.mkdir()
    editor=Editor(TARGET/'Sanctuary.uproject',args.port)
    plan=camera_plan()
    proof={}
    for scene in ('day','morning'):
        northwest.stage.ready(lambda:northwest.stage.route.load(editor,scene))
        with play_current(editor):
            for site in (('lanikai',) if scene=='day' else ('lanikai','owner')):
                proof[f'{scene}-{site}']=run_view(editor,output,scene,site,plan)
    if northwest.stage.central.files(TARGET)!=expect:
        raise RuntimeError('A saved file changed during the reflection controls')
    northwest.west.write_json(output/'complete.json',{'editor':editor.identity,'renders':proof})


if __name__=='__main__':
    main()
