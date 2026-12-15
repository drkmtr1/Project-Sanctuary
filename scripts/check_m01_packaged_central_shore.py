"""Run matched native 1080p shoreline captures and moving QA on the isolated packages."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np

import check_m01_packaged_pale_carbonate_sand as native
from analyze_m01_waterline_motion import polygon_mask, score
from capture_m01_packaged_beach_views import check_png, digest
from stage_m01_central_shore import ASSET_NAMES, ASSETS, NAME, OUTPUT, ROOT, SOURCE, TAG, TARGET, asset_hashes, guard
from stage_m01_daylight_50 import hashes, read_json, write_json
from stage_m01_fine_sand_exposure import GAME, OUTPUT as EXPOSURE


BASELINE = ROOT/f'.local/package-{SOURCE.name}/Windows'
CONTROL = ROOT/f'.local/package-{NAME}QAControl/Windows'
CANDIDATE = ROOT/f'.local/package-{NAME}/Windows'
MODES = {'baseline':CONTROL,'candidate':CANDIDATE}
WIDTH,HEIGHT = 1920,1080
POSES = {
    'central-day': ('day',17.553,112.216,2.858,36.,-22.),
    'owner-heading-day': ('day',216.,-17.,1.84619,98.,-33.),
    'owner-heading-morning': ('morning',216.,-17.,1.84619,98.,-33.),
    'e462-day': ('day',462.,-139.,2.16394,86.,-12.),
    'west-guide-day': ('day',-117.,186.,1.93,315.,-17.),
    'west-guide-morning': ('morning',-117.,186.,1.93,315.,-17.),
    'east-guide-day': ('day',374.,-96.,2.13,70.,-17.),
    'east-guide-morning': ('morning',374.,-96.,2.13,70.,-17.),
    'morning-shore': ('morning',145.,39.,2.04641,0.,-14.),
}
REGIONS = {
    'central': [[.02,.37],[.97,.28],[.97,.54],[.02,.73]],
    'owner': [[.015,.105],[.77,.105],[.75,.24],[.68,.44],[.58,.73],[.015,.70]],
    'e462': [[.015,.38],[.33,.32],[.60,.314],[.70,.36],[.65,.46],[.45,.48],[.35,.64],[.15,.76],[.015,.76]],
    'west': [[.017,.34],[.985,.34],[.985,.90],[.017,.90]],
    'east': [[.017,.34],[.985,.34],[.985,.90],[.017,.90]],
    'morning': [[.015,.34],[.30,.39],[.64,.42],[.97,.55],[.985,.92],[.40,.94],[.015,.71]],
}


def prepare():
    guard()
    source = read_json(EXPOSURE/'package-identity.json')
    saved = read_json(OUTPUT/'reopen.json')
    prior = read_json(OUTPUT/'qa-relink.json')['binary_sha256']
    if hashes(TARGET)!=saved['maps'] or asset_hashes()!=saved['assets']:
        raise RuntimeError('The reopened materials or maps changed before the package check')
    original_data = native.pak_hashes(BASELINE)
    if (digest(BASELINE/native.BINARY)!=source['qa_executable_sha256']
            or digest(CANDIDATE/native.BINARY)!=prior or digest(TARGET/GAME)!=prior):
        raise RuntimeError('Original FineSandEV020 or candidate binary identity differs')
    new_data = native.pak_hashes(CANDIDATE)
    if original_data!=source['data']['exposure'] or original_data==new_data:
        raise RuntimeError('Candidate archive needs the isolated shoreline cook')
    if CONTROL.parent.exists() or (OUTPUT/'package-identity.json').exists():
        raise FileExistsError('The controlled package and identity report need new names')
    cooked_base = Path('Saved/Cooked/Windows/Sanctuary')
    relative = Path(ASSETS)
    cooked = sorted((TARGET/cooked_base/relative).glob('*'))
    if (TARGET/cooked_base/relative).is_dir() and not (SOURCE/cooked_base/relative).exists():
        names = {p.stem for p in cooked if p.suffix=='.uasset'}
        if names!={str(n)+'_'+TAG for n in ASSET_NAMES}:
            raise RuntimeError(f'The cooked candidate omits a required shoreline asset: {names}')
    else:
        raise RuntimeError('Expected distinct local cooked shoreline asset packages')
    if CONTROL.parent.parent.resolve()!=(ROOT/'.local').resolve():
        raise RuntimeError('The separate control archive would escape the local workspace')
    shutil.copytree(BASELINE,CONTROL)
    shutil.copy2(CANDIDATE/native.BINARY,CONTROL/native.BINARY)
    symbols = native.BINARY.with_suffix('.pdb')
    if (CANDIDATE/symbols).is_file():
        shutil.copy2(CANDIDATE/symbols,CONTROL/symbols)
    if native.pak_hashes(CONTROL)!=original_data or native.pak_hashes(BASELINE)!=original_data:
        raise RuntimeError('The matched baseline control content differs')
    write_json(OUTPUT/'package-identity.json',dict(binary=prior,baseline_original_binary=source['qa_executable_sha256'],
        original_data=original_data,candidate_data=new_data,saved=saved['maps'],
        cooked_trial_assets={p.name:digest(p) for p in cooked if p.is_file()}))


def require_identity():
    identity = read_json(OUTPUT/'package-identity.json')
    rebind = OUTPUT/'package-qa-binary.json'
    executable = read_json(rebind)['binary'] if rebind.exists() else identity['binary']
    if (digest(BASELINE/native.BINARY)!=identity['baseline_original_binary']
            or native.pak_hashes(BASELINE)!=identity['original_data']):
        raise RuntimeError('The original packaged binary or cooked data changed')
    for mode,package in MODES.items():
        expected = identity['original_data' if mode=='baseline' else 'candidate_data']
        if (digest(package/native.BINARY)!=executable or native.pak_hashes(package)!=expected
                or digest((package/native.BINARY).parent/'CREDITS.md')!=digest(native.CREDITS)):
            raise RuntimeError(f'Test executable, cooked data or credits differ in {package}')


def rebind_qa(run):
    require_identity()
    identity = read_json(OUTPUT/'package-identity.json')
    path = OUTPUT/'package-qa-binary.json'
    compiled = read_json(OUTPUT/f'qa-relink-{run}.json')
    updated = compiled['binary_sha256']
    previous = read_json(path) if path.exists() else identity
    if digest(TARGET/GAME)!=updated or updated in (identity['binary'],previous['binary']):
        raise RuntimeError('Expected the replacement test binary with unchanged cooked data')
    if path.exists():
        write_json(OUTPUT/f"package-qa-binary-{previous['build']}.json",previous)
    for package in MODES.values():
        shutil.copy2(TARGET/GAME,package/native.BINARY)
        shutil.copy2((TARGET/GAME).with_suffix('.pdb'),(package/native.BINARY).with_suffix('.pdb'))
    receipt = OUTPUT/f'package-qa-binary-current-{run}.json'
    write_json(receipt,dict(binary=updated,initial_binary=identity['binary'],previous_binary=previous['binary'],build=run,
        note='Only the Development QA executables/symbols were rebound. Cooked data are byte-identical to package-identity.json.'))
    receipt.replace(path)
    require_identity()


def capture(name, package, folder):
    folder.mkdir()
    scene,*pose = POSES[name]
    flags = [f'-SanctuarySandTurnAudit={folder}', '-SanctuaryShorePose='+','.join(map(str,pose))]
    if scene=='morning':
        flags.append('-SanctuarySandTurnMorning')
    log,adapter = native.play(package,scene,flags,folder/'capture.log',85)
    if ('LogSanctuarySandTurn: Display: PASS:' not in log
            or not re.search(r'LogSanctuarySandTurn: Display: ADAPTATION 2 WAVE_OVERRIDE -1\.0',log)):
        raise RuntimeError(f'The native live-water camera audit failed in {folder}')
    pose_rows = re.findall(r'LogSanctuarySandTurn: Display: POSE (\d+) E=(-?[\d.]+) N=(-?[\d.]+) eye=([\d.]+) fov=([\d.]+)',log)
    samples = re.findall(r'LogSanctuarySandTurn: Display: FRAME (\d+) time=([\d.]+) world=([\d.]+)'
                         r' yaw=([\d.]+) pitch=(-?[\d.]+) feet=(-?[\d.]+)',log)
    frames = []
    if len(samples)!=len(pose_rows) or len(samples)<55:
        raise RuntimeError('The paired native frame and camera evidence is incomplete')
    for frame_row,actual in zip(samples,pose_rows):
        index = len(frames)
        elapsed,world,yaw,pitch,feet = map(float,frame_row[1:])
        actual_pose = list(map(float,actual[1:]))
        image = folder/f'frame-{index:03}.png'
        if (int(frame_row[0])!=index or int(actual[0])!=index or check_png(image)!=[WIDTH,HEIGHT]
                or (abs((yaw+90.-pose[3]+180.)%360.-180.)>.05 or abs(pitch-pose[4])>.05)
                or max(abs(x-y) for x,y in zip(actual_pose[:2],pose[:2]))>.2
                or abs(actual_pose[2]-(pose[2]+.69369))>.1):
            raise RuntimeError(f'Camera pose drift or incomplete 1080p frame at {image}')
        frames.append(dict(image=image.name,world_seconds=world,elapsed_seconds=elapsed,
            pose=[*actual_pose,yaw,pitch,feet]))
    times = np.array([row['world_seconds'] for row in frames])
    steps = np.diff(times)
    if min(steps)<=0. or max(steps)>=.5 or times[-1]-times[0]<13.5:
        raise RuntimeError('Native readback timing or duration was incomplete')
    result = dict(adapter=adapter,frame_count=len(frames),start_time=times[0],sample_seconds=times[-1]-times[0],
        max_gap_seconds=max(steps),frames=frames)
    write_json(folder/'capture.json',result)
    return result


def analyze(name, folder, data):
    frames = data['frames']
    plan = folder/'timestamps.ffconcat'
    lines = ['ffconcat version 1.0']
    for a,b in zip(frames,frames[1:]):
        lines.extend((f"file '{a['image']}'",f"duration {b['world_seconds']-a['world_seconds']:.6f}"))
    lines.append(f"file '{frames[-1]['image']}'")
    with plan.open('x',encoding='ascii') as stream:
        stream.write('\n'.join(lines)+'\n')
    command = ['ffmpeg','-hide_banner','-loglevel','error','-nostdin']
    subprocess.run([*command,'-n','-f','concat','-i',str(plan),'-vf','fps=30',
        '-c:v','libx264','-crf','17','-pix_fmt','yuv420p',str(folder/'sampled-motion.mp4')],check=True)
    mask = polygon_mask(WIDTH,HEIGHT,REGIONS[name.split('-')[0]])
    previous = None
    measured = []
    with subprocess.Popen([*command,'-i',str(folder/'frame-%03d.png'),'-vf','scale=in_range=full:out_range=full',
        '-pix_fmt','gray','-f','rawvideo','-'],stdout=subprocess.PIPE) as process:
        for row in frames:
            payload = process.stdout.read(WIDTH*HEIGHT)
            if len(payload)!=WIDTH*HEIGHT:
                raise RuntimeError('Lossless decoded frame ended early')
            gray = np.frombuffer(payload,dtype=np.uint8).reshape(HEIGHT,WIDTH)
            values,previous = score(gray,mask,previous)
            measured.append(dict(image=row['image'],world_seconds=row['world_seconds'],**values))
        if process.stdout.read(1) or process.wait(timeout=10):
            raise RuntimeError('Unexpected decoded frame count or decode status')
    ranked = {}
    for metric in ('near_black_pixels','strong_dark_4px_cells','sudden_dark_4px_cells'):
        worst = max(measured,key=lambda frame:frame[metric])
        ranked[metric] = {'maximum':worst[metric],'worst_frame':worst['image'],
            'positive_frames':sum(frame[metric]>0 for frame in measured)}
        if worst[metric]:
            shutil.copy2(folder/worst['image'],folder/f'{metric}.png')
    write_json(folder/'measured.json',dict(pose=POSES[name],roi=REGIONS[name.split('-')[0]],ranking=ranked,samples=measured))
    return dict(frame_count=data['frame_count'],seconds=data['sample_seconds'],largest_gap=data['max_gap_seconds'],ranked=ranked)


def series(output, sites, modes):
    evidence = {}
    for name in sites:
        evidence[name] = {}
        for mode in modes:
            folder = output/f'{name}-{mode}'
            data = capture(name,MODES[mode],folder)
            evidence[name][mode] = analyze(name,folder,data)
            print(name,mode,data['frame_count'],round(data['max_gap_seconds'],3),flush=True)
        if len(modes)==2:
            first,last = [read_json(output/f'{name}-{mode}'/'capture.json') for mode in modes]
            if max(abs(a-b) for a,b in zip(first['frames'][0]['pose'],last['frames'][0]['pose']))>.02:
                raise RuntimeError(f'The packaged A/B camera was not equivalent at {name}')
    write_json(output/'series.json',evidence)


def repeat(output):
    baseline,candidate = [output/f'owner-heading-day-{mode}' for mode in MODES]
    times = (9.2573,10.7555,15.0135)
    masks,rows = [],[]
    reference = read_json(baseline/'capture.json')['frames']
    staged = read_json(candidate/'capture.json')['frames']

    def luminance(folder, row):
        data = subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-nostdin',
            '-i',str(folder/row['image']),'-frames:v','1',
            '-vf','scale=in_range=full:out_range=full,crop=1140:615:50:120',
            '-pix_fmt','gray','-f','rawvideo','-'])
        return np.frombuffer(data,dtype=np.uint8).astype(np.int16)

    for target in times:
        after = min(staged,key=lambda row:abs(row['world_seconds']-target))
        before = min(reference,key=lambda row:abs(row['world_seconds']-after['world_seconds']))
        if abs(before['world_seconds']-after['world_seconds'])>.15:
            raise RuntimeError('Expected near-world-time baseline sample for shoreline repeat check')
        mask = luminance(candidate,after)-luminance(baseline,before)>18
        masks.append(mask)
        rows.append(dict(candidate=after,baseline=before,changed_pixels=int(mask.sum())))
    result = {}
    for a,b in ((0,1),(0,2),(1,2)):
        result[f'{a}-{b}'] = dict(spacing_s=rows[b]['candidate']['world_seconds']-rows[a]['candidate']['world_seconds'],
            bright_footprint_iou=float((masks[a]&masks[b]).sum()/(masks[a]|masks[b]).sum()))
    write_json(output/'owner-crest-repeat.json',dict(comparison=result,frames=rows,
        limits='Fixed E216 day view. Bright footprint is greater than +18 luma relative to a near-time baseline '
               'in a 1140 by 615 crop. This measures selected appearance matches and retains native rendering variation.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','rebind-qa','series','walk','dimensions','repeat'))
    parser.add_argument('--run',default='radeon')
    parser.add_argument('--mode',choices=MODES,action='append')
    parser.add_argument('--view',choices=POSES,action='append')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a simple fresh run label')
    if args.action=='prepare':
        prepare()
        return
    if args.action=='rebind-qa':
        rebind_qa(args.run)
        return
    if args.action=='repeat':
        repeat(OUTPUT/f'series-{args.run}')
        return
    require_identity()
    output = OUTPUT/f'{args.action}-{args.run}'
    output.mkdir()
    modes = args.mode or MODES
    if args.action=='series':
        series(output,args.view or POSES,modes)
    else:
        operation = native.moving_walk if args.action=='walk' else native.renderer_dimensions
        for mode in modes:
            operation(MODES[mode],output/mode)
            print(args.action,mode,'completed',flush=True)
        if args.action=='walk' and len(modes)==2:
            write_json(output/'common-window.json',native.common_walk_window(output))


if __name__=='__main__':
    main()
