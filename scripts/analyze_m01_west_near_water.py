"""Measure the E−120 discontinuity and inspect timed nearshore dark pixels."""

import argparse
from pathlib import Path
import shutil

import numpy as np

from analyze_m01_central_shore_transition import image, LUMA
from analyze_m01_waterline_motion import frame_scores, polygon_mask
from capture_m01_packaged_beach_views import check_png
from stage_m01_daylight_50 import read_json, write_json


REGION = [[.34,.29],[.987,.25],[.987,.92],[.34,.91]]
NEW_EDGE_REGION = [[.015,.28],[.985,.28],[.985,.84],[.015,.84]]
CONTACT_EDGE_REGION = [[.30,.28],[.987,.28],[.987,.79],[.30,.39]]
SHALLOWS_REGION = [[.015,.23],[.53,.23],[.53,.58],[.015,.58]]
TRANSECTS = (191.,193.,196.,200.,204.,208.)


def sample(path, projection):
    width,height=check_png(path)
    colors=image(path,width,height)
    points={(row['E'],row['N']):row['screen'] for row in projection['samples']}
    results=[]
    for north in TRANSECTS:
        strip=[]
        for east in (-120.35,-119.65):
            x,y=np.rint(np.array(points[east,north])*np.array([width,height])/projection['size']).astype(int)
            red,green,blue=colors[y-2:y+3,x-2:x+3,:].mean(axis=(0,1))
            strip.append(float(green-red))
        results.append(dict(north_m=north,west_chroma=strip[0],east_chroma=strip[1],jump=strip[1]-strip[0]))
    jumps=np.array([line['jump'] for line in results])
    return dict(viewport=[width,height],samples=results,median_jump=float(np.median(jumps)),
        median_absolute_jump=float(np.median(np.abs(jumps))))


def motion_scores(trial):
    result={}
    ranked=trial/'ranked'
    ranked.mkdir()
    for mode in ('baseline','expanded'):
        parent=trial/f'motion-{mode}'
        for scene in ('day','morning'):
            views=[('west',REGION),('new-edge',NEW_EDGE_REGION),('new-edge-contact',CONTACT_EDGE_REGION)]
            for view,roi in views:
                name=f'{scene}-{view}'
                path=parent/f'{name}.json'
                if not path.is_file():
                    continue
                record=read_json(path)
                rows=frame_scores(parent/name,record['frames'],roi)
                score={}
                for key in ('near_black_pixels','strong_dark_4px_cells','sudden_dark_4px_cells'):
                    maximum=max(rows,key=lambda row:row[key])
                    score[key]=maximum
                    if maximum[key]>0:
                        shutil.copy2(parent/name/maximum['image'],ranked/f'{name}-{mode}-{key}.png')
                result[f'{name}-{mode}']=dict(score=score,roi=roi,samples=record['frame_count'],
                    seconds=record['sampled_seconds'],max_gap=record['max_frame_gap_s'])
    return result


def outer_dark_stills(trial):
    result={}
    for scene in ('day','morning'):
        for view in ('western-shallows','western-limit'):
            for mode in ('baseline','expanded'):
                name=f'{scene}-{view}-{mode}-20'
                path=trial/f'{name}.png'
                width,height=check_png(path)
                clipped=(image(path,width,height)@LUMA<40.) & polygon_mask(width,height,SHALLOWS_REGION)
                result[name]=int(clipped.sum())
    return dict(roi=SHALLOWS_REGION,count_rgbluma_below_40=result)


def contact_projection(trial):
    tag='day-new-edge-contact-expanded-20'
    width,height=check_png(trial/f'{tag}.png')
    east,north,z,heading,pitch,fov=read_json(trial/f'{tag}-pose.json')['camera']
    heading,pitch,fov=np.deg2rad((heading,pitch,fov))
    forward=np.array([np.sin(heading)*np.cos(pitch),np.cos(heading)*np.cos(pitch),np.sin(pitch)])
    right=np.array([np.cos(heading),-np.sin(heading),0.])
    up=np.cross(right,forward)
    focal=width/(2.*np.tan(fov/2.))
    rows=[]
    for station in np.arange(341.,360.,2.):
        for edge in (-600.35,-600.,-599.65):
            delta=np.array([edge-east,station-north,.825-z])
            depth=delta@forward
            x=width/2.+focal*(delta@right)/depth
            y=height/2.-focal*(delta@up)/depth
            if depth>0 and 0<=x<width and 0<=y<height:
                rows.append(dict(east_m=edge,north_m=station,pixel=[x,y]))
    if not rows:
        raise RuntimeError('No water-plane ray for the relocated west edge landed on screen')
    return dict(approximate_plane_m=.825,viewport_px=[width,height],screen_samples=rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('diagnosis',type=Path)
    parser.add_argument('trial',type=Path)
    args=parser.parse_args()
    if (args.trial/'day-new-edge-contact-baseline-20.png').is_file():
        results=motion_scores(args.trial)
        if len(results)!=4:
            raise RuntimeError('The relocated wet-edge comparison requires both modes in both light cases')
        write_json(args.trial/'measured.json',dict(motion=results,contact_projection=contact_projection(args.trial),
            limits='Fixed wet-edge ROI at E−593/N337. Near-black thresholds rank samples and do not classify straight geometry.'))
        return
    projection=read_json(args.diagnosis/'screen-ground-projection.json')
    controls={name:sample(args.diagnosis/f'{name}.png',projection)
        for name in ('baseline','stock-ocean','without-bed','without-water','without-far')}
    checks={}
    for scene in ('day','morning'):
        for mode in ('baseline','expanded'):
            key=f'{scene}-west-{mode}-20'
            checks[key]=sample(args.trial/f'{key}.png',projection)
    write_json(args.trial/'measured.json',dict(color_controls=controls,trial=checks,
        motion=motion_scores(args.trial),outer_dark_stills=outer_dark_stills(args.trial),
        limits='Screen values sample green-minus-red on each side of the original E−120 rendered boundary '
               'using the approximate plane intersections and matched camera pose. '
               'The metric also responds to bright foam, reflection and ordinary short wave details. '
               'The viewport time series only covers the selected fixed edge view and sampled intervals.'))


if __name__=='__main__':
    main()
