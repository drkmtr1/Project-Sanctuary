"""Measure matched screenshots and scan sampled live frames from the shoreline trial."""

import argparse
from pathlib import Path
import subprocess

import numpy as np

from analyze_m01_waterline_motion import REGIONS, frame_scores, polygon_mask
from stage_m01_daylight_50 import read_json, write_json


LUMA = np.array([.2126, .7152, .0722])
REGIONS_BY_VIEW = {
    'central-shallows': [[.02,.39],[.97,.295],[.97,.52],[.02,.70]],
    'owner-contact': REGIONS['contact-e216'],
    'morning-shore': REGIONS['e145-morning'],
}


def image(path, width, height):
    data = subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-nostdin',
        '-i',str(path),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
    return np.frombuffer(data,dtype=np.uint8).reshape(height,width,3).astype(np.float32)


def stills(directory, frames):
    results = {}
    for tag,snapshot in frames.items():
        view, mode, phase = tag.rsplit('-',2)
        if mode == 'baseline':
            continue
        width,height = snapshot['image']['dimensions_px']
        baseline = image(directory/f'{view}-baseline-{phase}.png',width,height)
        staged = image(directory/f'{tag}.png',width,height)
        difference = staged-baseline
        luminance = difference @ LUMA
        row = dict(mean_absolute_rgb=float(np.abs(difference).mean()),
            frame_pct_abs_luma_12=float(np.mean(np.abs(luminance)>12.)*100.))
        if view == 'central-shallows':
            y,x = np.mgrid[:height,:width]
            # Correct for the diagonal shoreline; these are image-space shifts, not metres.
            shore_relative_rows = y + (.103*height/550.)*(1013./width)*x
            selected = (luminance > 12.) & (x > .14*width) & (x < .73*width)
            selected &= (shore_relative_rows > .39*height) & (shore_relative_rows < .61*height)
            row['bright_crest_pixels'] = int(selected.sum())
            if selected.any():
                row['bright_crest_median_shore_relative_rows'] = float(np.median(shore_relative_rows[selected]))
            shoreline = polygon_mask(width,height,REGIONS_BY_VIEW[view])
            row['shore_roi_darker_by_5_pixels'] = int(((luminance < -5.) & shoreline).sum())
        results[tag] = row
    return results


def motion(directory):
    counts = {}
    for mode in ('baseline','combined'):
        parent = directory/f'motion-{mode}'
        for name, region in REGIONS_BY_VIEW.items():
            section = read_json(parent/f'{name}.json')
            scores = frame_scores(parent/name,section['frames'],region)
            metrics = ('near_black_pixels','strong_dark_4px_cells','sudden_dark_4px_cells')
            counts[f'{name}-{mode}'] = {
                **{key:section[key] for key in ('frame_count','sampled_seconds','max_frame_gap_s')},
                'roi':region,
                'maximum':{key:max(row[key] for row in scores) for key in metrics},
                'above_zero_frames':{key:sum(row[key]>0 for row in scores) for key in metrics},
            }
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    args = parser.parse_args()
    directory = args.run.resolve(strict=True)
    run = read_json(directory/'complete.json')
    result = dict(stills=stills(directory,run['fixed_frames']),motion=motion(directory),
        limits='Brightness differences include camera auto exposure and temporal rendering. '
               'Dark-frame ranking uses code values below 40 and local contrast at fixed waterline ROIs. '
               'Samples can miss flashes between readbacks.')
    write_json(directory/'measured.json',result)


if __name__ == '__main__':
    main()
