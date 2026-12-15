"""Compare the separate northwest Win64 candidate with the SubmergedBed package."""

import argparse
from pathlib import Path
import re
from unittest.mock import patch

import check_m01_packaged_e410_apron as apron_qa
import check_m01_packaged_e410_submerged_bed as parent_qa
import stage_m01_northwest_shoreline as stage


ROOT,SOURCE,TARGET,OUTPUT=stage.ROOT,stage.SOURCE,stage.TARGET,stage.OUTPUT
west,digest,native,shoreline=stage.west,stage.digest,apron_qa.native,apron_qa.shoreline
PACKAGES={'baseline':parent_qa.PACKAGES['candidate'],'candidate':ROOT/f'.local/package-{stage.NAME}/Windows'}
SITES={'reported':'reported','middle':'middle','west':'west','east':'inherited-corner','bedend':'inherited-bed-end'}
REGIONS={
    'reported':[[.058,.28],[.32,.28],[.32,.45],[.058,.45]],
    'middle':[[.015,.36],[.985,.36],[.985,.62],[.015,.62]],
    'west':[[.015,.35],[.985,.35],[.985,.65],[.015,.65]],
    'east':[[.008,.48],[.45,.48],[.45,.60],[.29,.70],[.008,.77]],
    'bedend':[[.015,.32],[.985,.32],[.985,.58],[.015,.58]],
}


def prepare():
    parent_qa.identity()
    original=stage.guard()
    reopened=west.read_json(OUTPUT/'reopen.json')
    archives={mode:native.pak_hashes(path) for mode,path in PACKAGES.items()}
    baseline=west.read_json(stage.parent.OUTPUT/'package-identity.json')
    if (west.hashes(TARGET)!=reopened['maps'] or archives['baseline']!=baseline['archives']['candidate']
            or archives['baseline']==archives['candidate']):
        raise RuntimeError('Expected the verified separate northwest maps and exact SubmergedBed archive')
    credits=digest(native.CREDITS)
    for path in PACKAGES.values():
        game=path/native.BINARY
        if digest(game)!=original['game'] or digest(game.parent/'CREDITS.md')!=credits:
            raise RuntimeError('The underlying native build or credits changed')
    keep=dict(apron_qa.PROTECTED)
    for name in (stage.parent.ASSET,stage.parent.apron.ASSET):
        asset=Path(name)
        keep[asset.parent]=(asset.stem,)
    protected={}
    for relative,stems in keep.items():
        for stem in stems:
            a,b=(apron_qa.files(project,relative,stem) for project in (SOURCE,TARGET))
            if not a or a!=b:
                raise RuntimeError(f'Cooked retained asset differs: {stem}')
            protected.update({(relative/key).as_posix():value for key,value in a.items()})
    maps={}
    for scene,path in stage.route.MAPS.items():
        a,b=(apron_qa.files(project,path.parent,path.stem) for project in (SOURCE,TARGET))
        if not a or not b or a==b:
            raise RuntimeError(f'The updated {scene} level did not cook separately')
        maps[scene]=dict(baseline=a,candidate=b)
    mesh=Path(stage.ASSET)
    closure=apron_qa.files(TARGET,mesh.parent,mesh.stem)
    if not closure or apron_qa.files(SOURCE,mesh.parent,mesh.stem):
        raise RuntimeError('The new closure is absent or contaminates the previous cook')
    west.write_json(OUTPUT/'package-identity.json',dict(binary=original['game'],credits=credits,archives=archives,
        protected=protected,maps=reopened['maps'],cooked_maps=maps,cooked_closure=closure))


def identity():
    result=west.read_json(OUTPUT/'package-identity.json')
    if west.hashes(TARGET)!=result['maps']:
        raise RuntimeError('Saved northwest maps changed')
    for mode,path in PACKAGES.items():
        game=path/native.BINARY
        if (native.pak_hashes(path)!=result['archives'][mode] or digest(game)!=result['binary']
                or digest(game.parent/'CREDITS.md')!=result['credits']):
            raise RuntimeError(f'The {mode} native archive changed')


def motion(output):
    receipts=west.read_json(OUTPUT/'reopen.json')['results']
    evidence={}
    shoreline.REGIONS.update(REGIONS)
    for scene in stage.SCENES:
        for site,key in SITES.items():
            view=f'{site}-{scene}'
            shoreline.POSES[view]=(scene,*receipts[scene]['poses'][key])
            poses={}
            metrics={}
            for mode,archive in PACKAGES.items():
                folder=output/f'{view}-{mode}'
                captured=shoreline.capture(view,archive,folder)
                poses[mode]=captured['frames'][0]['pose']
                metrics[mode]=shoreline.analyze(view,folder,captured)
                print(view,mode,metrics[mode]['frame_count'],'native frames',flush=True)
            if max(abs(a-b) for a,b in zip(poses['baseline'],poses['candidate']))>.02:
                raise RuntimeError(f'The native paired pose changed in {view}')
            evidence[view]=metrics
    west.write_json(output/'series.json',evidence)
    apron_qa.west_measure.comparisons(output)
    west.write_json(output/'verified-black-patches.json',verify_black_patches(evidence))


def verify_black_patches(evidence):
    observed={}
    for scene in stage.SCENES:
        for site in SITES:
            view=f'{site}-{scene}'
            pair=evidence[view]
            if any(hold['frame_count']!=60 or hold['seconds']<14.5 or hold['largest_gap']>.35
                   for hold in pair.values()):
                raise RuntimeError(f'Insufficient motion sampling in {view}')
            counts={mode:pair[mode]['ranked']['near_black_pixels'] for mode in PACKAGES}
            if site=='reported' and counts['baseline']['positive_frames']==0:
                raise RuntimeError(f'Baseline no longer reproduces the reported black wedge in {view}')
            if counts['candidate']['positive_frames']:
                raise RuntimeError(f'Near-black pixels persist in the candidate shoreline polygon in {view}')
            observed[view]=counts
    return {'passed':True,'near_black_grayscale_below':40,'sampled_views':observed}


def footing(output):
    positions={}
    for scene in stage.SCENES:
        walk=west.read_json(OUTPUT/'reopened'/f'{scene}-seam-walk.json')
        inputs={name:[row['e'],row['n'],row['feet'],88.,-12.]
                for name,row in [('retained-ground',walk[0]),('restored-ground',walk[-1])]}
        positions[scene]=apron_qa.planted.views(output/scene,scene,inputs,PACKAGES['candidate'])
        print(scene,'native cooked pawn grounded on both sides of the closure join',flush=True)
    west.write_json(output/'complete.json',positions)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','motion','footing','engine-walk','dimensions'))
    parser.add_argument('--run',default='radeon')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple report label')
    if args.action=='prepare':
        prepare()
    else:
        identity()
        output=OUTPUT/f'{args.action}-{args.run}'
        output.mkdir()
        if args.action=='motion':
            motion(output)
        elif args.action=='footing':
            footing(output)
        elif args.action=='dimensions':
            native.renderer_dimensions(PACKAGES['candidate'],output/'candidate')
        else:
            with patch.object(apron_qa,'PACKAGES',PACKAGES):
                apron_qa.engine_walk(output)
