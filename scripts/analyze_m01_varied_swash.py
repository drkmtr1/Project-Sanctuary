"""Measure sampled foam recurrence and rank dark shoreline pixels in the live holds."""

import argparse
from pathlib import Path
import shutil
import subprocess

import numpy as np

from analyze_m01_central_shore_transition import LUMA, image
from analyze_m01_waterline_motion import frame_scores
from capture_m01_packaged_beach_views import check_png
from check_m01_packaged_central_shore import REGIONS
from check_m01_varied_swash import OWNER
from stage_m01_daylight_50 import read_json, write_json


REPEAT_CLOCKS = (2.6,3.92,8.4,9.72,14.2,15.52,20.,21.32)
LIVE_INTERVALS = (1.4,5.8,6.17,8.73,11.6)


def footprint_metrics(output,name,modes,clocks,control_times):
    first=output/f'{name}-clear-{control_times[0]:.2f}.png'
    width,height=check_png(first)
    ys=slice(round(height*.11),round(height*.68))
    xs=slice(round(width*.026),round(width*.619))

    def luma(mode,time):
        path=output/f'{name}-{mode}-{time:.2f}.png'
        if check_png(path)!=[width,height]:
            raise RuntimeError(f'Mismatched comparison image size in {path}')
        return image(path,width,height)[ys,xs]@LUMA

    controls=[luma('clear',t) for t in control_times]
    reference=np.mean(controls,axis=0)
    common={}
    for mode in modes:
        masks={}
        for time in clocks:
            masks[time]=(luma(mode,time)-reference)>18.
        pairs=[]
        for index,time in enumerate(clocks):
            for other in clocks[index+1:]:
                if not np.isclose(other-time,5.8,atol=1e-4):
                    continue
                a,b=masks[time],masks[other]
                occupied=int((a|b).sum())
                pairs.append(dict(foam_seconds=[time,other],union_px=occupied,
                    bright_footprint_iou=float((a&b).sum()/occupied) if occupied else None))
        populated=[p['bright_footprint_iou'] for p in pairs if p['union_px']>=30]
        common[mode]=dict(bright_pixels_by_time={str(t):int(mask.sum()) for t,mask in masks.items()},
            median_repeat_iou=float(np.median(populated)) if populated else None,repeat_pairs=pairs)
    return dict(viewport_px=[width,height],clear_repeat_mae=float(np.abs(controls[-1]-controls[0]).mean()),
        modes=common)


def live_metrics(output):
    result={}
    ranking=output/'ranked'
    ranking.mkdir()
    for mode in ('prior','varied'):
        parent=output/f'motion-{mode}'
        for path in sorted(parent.glob('*.json')):
            if path.name.endswith(('-before.json','-after.json')):
                continue
            sampled=read_json(path)
            name=path.stem
            direct=parent/name
            rows=frame_scores(direct,sampled['frames'],REGIONS[name.split('-')[0]])
            summary={}
            for metric in ('near_black_pixels','strong_dark_4px_cells','sudden_dark_4px_cells'):
                worst=max(rows,key=lambda row:row[metric])
                summary[metric]=dict(peak=worst[metric],positive_frames=sum(row[metric]>0 for row in rows),
                    time=worst['world_seconds'],image=worst['image'])
                if worst[metric] and metric!='sudden_dark_4px_cells':
                    shutil.copy2(direct/worst['image'],ranking/f'{name}-{mode}-{metric}.png')
            result[f'{name}-{mode}']={**{key:sampled[key] for key in ('frame_count','sampled_seconds','max_frame_gap_s')},
                'viewport_px':sampled['frames'][0]['dimensions_px'],'ranking':summary}
    return result


def live_footprints(output,name,mode):
    parent=output/f'motion-{mode}'
    frames=read_json(parent/f'{name}.json')['frames']
    width,height=frames[0]['dimensions_px']
    left,top=round(width*.026),round(height*.11)
    crop_width,crop_height=round(width*.619)-left,round(height*.68)-top
    pipeline=f'scale=in_range=full:out_range=full,format=gray,crop={crop_width}:{crop_height}:{left}:{top}'
    command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-i',str(parent/name/'%04d.png'),
             '-vf',pipeline,'-pix_fmt','gray','-f','rawvideo','-']
    decoded=subprocess.check_output(command)
    stack=np.frombuffer(decoded,dtype=np.uint8).reshape(len(frames),crop_height,crop_width)
    bright=stack>(np.median(stack,axis=0)+18.)
    times=np.array([frame['world_seconds'] for frame in frames])
    statistics={}
    for delay in LIVE_INTERVALS:
        pairs=[]
        for index, time in enumerate(times):
            target=time+delay
            nearest=int(np.argmin(abs(times-target)))
            if abs(times[nearest]-target)>.13 or nearest<=index:
                continue
            a,b=bright[index],bright[nearest]
            union=(a|b).sum()
            if union>=30:
                pairs.append((a&b).sum()/union)
        statistics[str(delay)]={'pairs':len(pairs),'median_iou':float(np.median(pairs)) if pairs else None,
            'p90_iou':float(np.percentile(pairs,90)) if pairs else None}
    return statistics


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--screen',action='store_true')
    args=parser.parse_args()
    output=args.directory.resolve(strict=True)
    modes=('prior','varied')
    if args.screen:
        report=footprint_metrics(output,OWNER[0],modes,(2.6,8.4,14.2),(2.6,))
        write_json(output/'screen-metrics.json',report)
    else:
        read_json(output/'complete.json')
        check={name:footprint_metrics(output,name,modes,REPEAT_CLOCKS,(2.6,14.2)) for name in OWNER}
        variable={name:{mode:live_footprints(output,name,mode) for mode in modes} for name in OWNER}
        write_json(output/'measured.json',dict(fixed=check,live=live_metrics(output),live_recurrence=variable,
            limits='Frozen native Gerstner phase at 20 s; two clear controls share the saved damp tint. '
                   'Footprint means +18 code values of luma in the normalized E216 waterside crop. '
                   'Fixed footprints use a clear reference. Live footprints use each stack’s per-pixel median, so '
                   'they can include bright wave details in addition to foam and only compare sampled views.'))


if __name__=='__main__':
    main()
