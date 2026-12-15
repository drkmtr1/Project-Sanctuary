"""Compare the two CentralShore packages using their identical Development QA executable."""

import argparse
from pathlib import Path
import re
import subprocess

import numpy as np

import check_m01_packaged_central_shore as prior
from check_m01_packaged_pale_carbonate_sand import BINARY, common_walk_window, moving_walk, pak_hashes, renderer_dimensions
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_varied_swash import DESTINATION, MATERIAL_NAMES, NAME, OUTPUT, ROOT, SOURCE, TAG, TARGET, asset_hashes, digest, guard


CANDIDATE=ROOT/f'.local/package-{NAME}/Windows'
PACKAGES={'baseline':prior.CANDIDATE,'candidate':CANDIDATE}
SITES=('owner-heading-day','owner-heading-morning','west-guide-day','east-guide-day',
       'west-guide-morning','east-guide-morning','e462-day')
REFERENCE=prior.OUTPUT/'series-radeon'
COOKED=Path('Saved/Cooked/Windows/Sanctuary')
PROTECTED_COOKED=Path('Content/GeneratedLocal/M01ShoreTransitionQA')
DAMP_AND_GUIDE=('M_ParkLawn_CentralShore','M_Sand03_Approx_CentralShore','T_CentralShore_CentralShore')


def prepare():
    source=guard()
    prior.require_identity()
    installed=read_json(OUTPUT/'reopen.json')
    if hashes(TARGET)!=installed['maps'] or asset_hashes()!=installed['assets']:
        raise RuntimeError('Saved varied water assets or assigned maps changed after reopen')
    if any(digest(path/BINARY)!=source['binary'] for path in PACKAGES.values()):
        raise RuntimeError('A native package executable differs from the matched CentralShore driver')
    same={}
    for name in DAMP_AND_GUIDE:
        original=SOURCE/COOKED/PROTECTED_COOKED
        updated=TARGET/COOKED/PROTECTED_COOKED
        before={p.name:digest(p) for p in original.glob(name+'.*') if p.is_file()}
        after={p.name:digest(p) for p in updated.glob(name+'.*') if p.is_file()}
        if not before or before!=after:
            raise RuntimeError(f'The cooked damp-sand or shoreline guide package differs: {name}')
        same.update(before)
    cooked={p.name:digest(p) for p in (TARGET/COOKED/DESTINATION).glob('*') if p.is_file()}
    expected={f'{name}_{TAG}.uasset' for name in MATERIAL_NAMES}
    if {name for name in cooked if name.endswith('.uasset')}!=expected:
        raise RuntimeError('The three varied ocean material packages must appear in the new cook')
    old_data=pak_hashes(PACKAGES['baseline'])
    new_data=pak_hashes(PACKAGES['candidate'])
    old_identity=read_json(prior.OUTPUT/'package-identity.json')
    if old_data!=old_identity['candidate_data'] or old_data==new_data:
        raise RuntimeError('The prior untouched archive and a new candidate cook are required')
    write_json(OUTPUT/'package-identity.json',dict(binary=source['binary'],baseline=old_data,candidate=new_data,
        unchanged_cooked=same,varied_water_cooked=cooked,saved_maps=installed['maps']))


def require_identity():
    manifest=read_json(OUTPUT/'package-identity.json')
    for name, path in PACKAGES.items():
        if (digest(path/BINARY)!=manifest['binary'] or pak_hashes(path)!=manifest[name]
                or digest((path/BINARY).parent/'CREDITS.md')!=digest(prior.native.CREDITS)):
            raise RuntimeError(f'Unexpected Win64 archive content in {path}')


def series(output, views, modes):
    evidence={}
    for name in views:
        evidence[name]={}
        capture={}
        for mode in modes:
            folder=output/f'{name}-{mode}'
            capture[mode]=prior.capture(name,PACKAGES[mode],folder)
            evidence[name][mode]=prior.analyze(name,folder,capture[mode])
            summary=evidence[name][mode]
            print(name,mode,summary['frame_count'],round(summary['largest_gap'],3),
                  summary['ranked']['near_black_pixels']['maximum'],flush=True)
        if len(capture)==2:
            a,b=[capture[mode]['frames'][0]['pose'] for mode in ('baseline','candidate')]
            if max(abs(x-y) for x,y in zip(a,b))>.02:
                raise RuntimeError(f'The paired game camera did not match for {name}')
    write_json(output/'series.json',evidence)


def luminance_stack(folder):
    frames=read_json(folder/'capture.json')['frames']
    data=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-nostdin',
        '-i',str(folder/'frame-%03d.png'),'-vf','scale=in_range=full:out_range=full,format=gray,crop=1140:615:50:120',
        '-pix_fmt','gray','-f','rawvideo','-'])
    stack=np.frombuffer(data,dtype=np.uint8).reshape(len(frames),615,1140)
    return np.array([x['world_seconds'] for x in frames]),stack


def footprint(scan,reference):
    times,frames=scan
    reference_times,clear=reference
    differences=np.abs(times[:,None]-reference_times[None,:])
    closest=np.argmin(differences,axis=1)
    valid=np.min(differences,axis=1)<=.15
    if valid.sum()<len(times)*.85:
        raise RuntimeError('Too few packaged frames have a matched reference within 0.15 s')
    masks=frames[valid].astype(np.int16)-clear[closest[valid]]>18
    return times[valid],masks


def overlap(times,masks):
    scores={}
    for lag in (1.4,5.8,6.17,8.73,11.6):
        values=[]
        for index,time in enumerate(times):
            nearest=int(np.argmin(abs(times-(time+lag))))
            if nearest<=index or abs(times[nearest]-time-lag)>.15:
                continue
            a,b=masks[index],masks[nearest]
            union=(a|b).sum()
            if union>=120:
                values.append((a&b).sum()/union)
        if len(values)<6:
            raise RuntimeError(f'Too few paired bright-footprint samples for {lag:g} seconds')
        scores[str(lag)]=dict(pairs=len(values),median_iou=float(np.median(values)),
            p90_iou=float(np.percentile(values,90)),maximum_iou=float(np.max(values)))
    return scores


def recurrence(output):
    results={}
    for site in ('owner-heading-day','owner-heading-morning'):
        reference=luminance_stack(REFERENCE/f'{site}-baseline')
        comparison={}
        for mode in PACKAGES:
            times,masks=footprint(luminance_stack(output/f'{site}-{mode}'),reference)
            counts=masks.sum(axis=(1,2))
            comparison[mode]=dict(frame_count=len(times),bright_pixel_median=float(np.median(counts)),
                bright_pixel_maximum=int(np.max(counts)),intervals=overlap(times,masks))
        results[site]=comparison
    write_json(output/'foam-recurrence.json',dict(views=results,
        method='Bright occupancy uses +18 luma units over a near-world-time FineSandEV020 frame. '
               'The 1140 by 615 crop covers the E216 waterside. Closest time matches are within 0.15 s. '
               'Repeated footprint is intersection divided by union. Ordinary specular/wave variation is present.'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','series','recurrence','walk','dimensions'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--view',action='append',choices=SITES)
    parser.add_argument('--mode',action='append',choices=PACKAGES)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('A simple fresh run label is required')
    if args.action=='prepare':
        prepare()
        return
    if args.action=='recurrence':
        recurrence(OUTPUT/f'series-{args.run}')
        return
    require_identity()
    output=OUTPUT/f'{args.action}-{args.run}'
    output.mkdir()
    modes=args.mode or PACKAGES
    if args.action=='series':
        series(output,args.view or SITES,modes)
    elif args.action=='walk':
        for mode in modes:
            moving_walk(PACKAGES[mode],output/mode)
            print(mode,'native walk complete',flush=True)
        if len(modes)==2:
            write_json(output/'common-window.json',common_walk_window(output))
    else:
        for mode in modes:
            renderer_dimensions(PACKAGES[mode],output/mode)
            print(mode,'renderer dimensions verified',flush=True)


if __name__=='__main__':
    main()
