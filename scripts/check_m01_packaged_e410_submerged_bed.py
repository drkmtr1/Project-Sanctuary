"""Validate the separate E410 seabed cook against the existing E410 package."""

import argparse
from pathlib import Path
import re
from unittest.mock import patch

import check_m01_packaged_e410_apron as prior
import stage_m01_e410_submerged_bed as stage


ROOT,SOURCE,TARGET,OUTPUT=stage.ROOT,stage.SOURCE,stage.TARGET,stage.OUTPUT
west,digest,native,shoreline=stage.west,stage.digest,prior.native,prior.shoreline
PACKAGES={'baseline':prior.PACKAGES['candidate'],'candidate':ROOT/f'.local/package-{stage.NAME}/Windows'}
SITES={'corner':'corner','natural':'natural-west','black':'black-control'}
REGIONS={
    'corner':[[.008,.48],[.45,.48],[.45,.60],[.29,.70],[.008,.77]],
    'natural':[[.015,.32],[.985,.32],[.985,.58],[.015,.58]],
    'black':[[.058,.28],[.32,.28],[.32,.45],[.058,.45]],
}


def prepare():
    prior.identity()
    recorded=stage.guard()
    reopened=west.read_json(OUTPUT/'reopen.json')
    archives={mode:native.pak_hashes(path) for mode,path in PACKAGES.items()}
    baseline=west.read_json(stage.apron.OUTPUT/'package-identity.json')
    if (west.hashes(TARGET)!=reopened['maps'] or archives['baseline']!=baseline['archives']['candidate']
            or archives['baseline']==archives['candidate']):
        raise RuntimeError('Expected the exact reopened maps and separate E410 game archives')
    credits=digest(native.CREDITS)
    for path in PACKAGES.values():
        game=path/native.BINARY
        if digest(game)!=recorded['game'] or digest(game.parent/'CREDITS.md')!=credits:
            raise RuntimeError('Native code or credits changed during the map-only cook')
    keep=dict(prior.PROTECTED)
    apron=Path(stage.apron.ASSET)
    keep[apron.parent]=(apron.stem,)
    protected={}
    for relative,stems in keep.items():
        for stem in stems:
            a,b=(prior.files(project,relative,stem) for project in (SOURCE,TARGET))
            if not a or a!=b:
                raise RuntimeError(f'Existing cooked asset differs: {stem}')
            protected.update({(relative/key).as_posix():value for key,value in a.items()})
    maps={}
    for scene,path in stage.route.MAPS.items():
        a,b=(prior.files(project,path.parent,path.stem) for project in (SOURCE,TARGET))
        if not a or not b or a==b:
            raise RuntimeError(f'The updated {scene} map did not cook separately')
        maps[scene]={'baseline':a,'candidate':b}
    asset=Path(stage.ASSET)
    seabed=prior.files(TARGET,asset.parent,asset.stem)
    if not seabed or prior.files(SOURCE,asset.parent,asset.stem):
        raise RuntimeError('The verified new seabed asset is absent or exists in the prior cook')
    west.write_json(OUTPUT/'package-identity.json',dict(binary=recorded['game'],credits=credits,
        archives=archives,protected=protected,maps=reopened['maps'],cooked_maps=maps,cooked_seabed=seabed))


def identity():
    result=west.read_json(OUTPUT/'package-identity.json')
    if west.hashes(TARGET)!=result['maps']:
        raise RuntimeError('Saved candidate maps changed')
    for mode,path in PACKAGES.items():
        game=path/native.BINARY
        if (native.pak_hashes(path)!=result['archives'][mode] or digest(game)!=result['binary']
                or digest(game.parent/'CREDITS.md')!=result['credits']):
            raise RuntimeError(f'The exact {mode} package changed')


def motion(output):
    receipts=west.read_json(OUTPUT/'reopen.json')['results']
    result={}
    shoreline.REGIONS.update(REGIONS)
    for scene in stage.SCENES:
        for site,key in SITES.items():
            view=f'{site}-{scene}'
            shoreline.POSES[view]=(scene,*receipts[scene]['poses'][key])
            scores={}
            recorded={}
            for mode,archive in PACKAGES.items():
                folder=output/f'{view}-{mode}'
                captured=shoreline.capture(view,archive,folder)
                recorded[mode]=captured['frames'][0]['pose']
                scores[mode]=shoreline.analyze(view,folder,captured)
                print(view,mode,scores[mode]['frame_count'],'native frames',flush=True)
            if max(abs(a-b) for a,b in zip(recorded['baseline'],recorded['candidate']))>.02:
                raise RuntimeError(f'The matched camera differs in {view}')
            result[view]=scores
    west.write_json(output/'series.json',result)
    prior.west_measure.comparisons(output)


def corner_luma(output):
    source=west.read_json(stage.trial.OUTPUT/'packaged-with-original/day-source-projection.json')['rows']
    coordinates=[p['uv'] for p in source if p['uv'][0]<.23 and .57<=p['uv'][1]<=.73
                 and p['median_RGB']['packaged'][1]<105]
    if len(coordinates)!=9:
        raise RuntimeError('Expected the same nine diagnosed still-water pixels')
    pairs=west.read_json(output/'comparison-times.json')
    result={}
    for scene in stage.SCENES:
        key=f'corner-{scene}'
        values=[]
        for pair in pairs[key]:
            medians={}
            for mode in PACKAGES:
                picture=native.pixels.read_image(output/f'{key}-{mode}'/pair[mode])
                height,width=picture.shape[:2]
                points=[]
                for u,v in coordinates:
                    x,y=int(u*width),int(v*height)
                    luma=native.pixels.luma(picture[y-3:y+4,x-3:x+4])
                    points.append(float(native.np.median(luma)))
                medians[mode]=float(native.np.median(points))
            values.append(dict(luma_255=medians,**pair))
        result[scene]=values
    west.write_json(output/'corner-luma.json',result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','motion','corner-luma','engine-walk','dimensions'))
    parser.add_argument('--run',default='radeon')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple report label')
    if args.action=='prepare':
        prepare()
    elif args.action=='corner-luma':
        identity()
        corner_luma(OUTPUT/f'motion-{args.run}')
    else:
        identity()
        output=OUTPUT/f'{args.action}-{args.run}'
        output.mkdir()
        if args.action=='motion':
            motion(output)
        elif args.action=='dimensions':
            native.renderer_dimensions(PACKAGES['candidate'],output/'candidate')
        else:
            with patch.object(prior,'PACKAGES',PACKAGES):
                prior.engine_walk(output)
