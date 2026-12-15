"""Relink the existing Development camera audit for three exact West600 views."""

from pathlib import Path
import os
import shutil
import subprocess

import check_m01_packaged_west_zone as package
from check_m01_west_near_water_trial import VIEWS
from stage_m01_west_zone import OUTPUT, ROOT, digest, read_json, write_json


BUILD = ROOT/'.local/m01-west600-motion-qa-sdk'
ENGINE_WORKING = Path('C:/UE59Sanctuary/Engine/Source')
SDK = Path('C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64')
PRIOR = ROOT/'.local/FallRecoveryTrialV2Daylight50FineSandEV020CentralShore/Intermediate/CentralShoreQA/shorelineqa3'
PREVIOUS_RECEIPT = ROOT/'reports/local/m01-central-shore-saved/qa-relink-shorelineqa3.json'
DRIVER = 'SanctuarySandTurnAudit.cpp'
INPUTS = ('Module.SanctuaryFallRecovery.cpp','shore-compile.rsp','shore-link.rsp')
WINDOW = 'FMath::Abs(E)>500. || FMath::Abs(N)>300.'
MOTION_SITES = ('new-edge-contact','western-shallows','western-limit')


def motion_driver(source):
    cutoff='                    bInvalidShorePose = '+WINDOW
    if source.count(cutoff)!=1:
        raise RuntimeError('Expected the existing Development audit region check')
    poses=[]
    for name in MOTION_SITES:
        terms=(f'FMath::IsNearlyEqual({key}, {value:.5f}, .001)'
            for key,value in zip(('E','N','Z','Heading','Pitch'),VIEWS[name]))
        poses.append('('+' && '.join(terms)+')')
    extension='                    const bool bWest600AuditPose =\n                        '+' ||\n                        '.join(poses)+';\n'
    addition='                    bInvalidShorePose = (('+WINDOW+') && !bWest600AuditPose)'
    return source.replace(cutoff,extension+addition,1)


def configure():
    package.require_identity()
    previous=read_json(PREVIOUS_RECEIPT)
    archived=read_json(OUTPUT/'package-identity.json')
    if (digest(PRIOR/DRIVER)!=previous['driver_sha256'] or digest(PRIOR/'Sanctuary.exe')!=previous['binary_sha256']
            or previous['binary_sha256']!=archived['binary']):
        raise RuntimeError('The existing matched native QA binary and build receipt are required')
    held={Path(name):sha for name,sha in previous['held_link_inputs'].items()}
    held.update({path:digest(path) for path in (PRIOR/DRIVER,*(PRIOR/p for p in INPUTS))})
    if any(digest(path)!=sha for path,sha in held.items()):
        raise RuntimeError('A retained response file or source differs from the recorded native build')
    if BUILD.parent.resolve()!=(ROOT/'.local').resolve() or BUILD.exists():
        raise RuntimeError('Expected a fresh local native audit output')
    BUILD.mkdir()
    (BUILD/DRIVER).write_text(motion_driver((PRIOR/DRIVER).read_text(encoding='utf-8')),encoding='utf-8')
    for name in INPUTS:
        text=(PRIOR/name).read_text(encoding='utf-8-sig')
        if PRIOR.as_posix() not in text:
            raise RuntimeError(f'The retained response does not contain its own scratch path: {name}')
        relocated=text.replace(PRIOR.as_posix(),BUILD.as_posix())
        if PRIOR.as_posix() in relocated:
            raise RuntimeError(f'An earlier scratch output remains in {name}')
        (BUILD/name).write_text(relocated,encoding='utf-8')
    return previous,held


def build():
    if not (SDK/'mt.exe').is_file():
        raise RuntimeError('Expected the same Windows SDK manifest tool used by the retained link')
    previous,held=configure()
    compiler=Path(previous['compiler'])
    linker=compiler.with_name('link.exe')
    environment={**os.environ,'PATH':str(SDK)+os.pathsep+os.environ.get('PATH','')}
    for program,response,kind in ((compiler,'shore-compile.rsp','compile'),(linker,'shore-link.rsp','link')):
        with (OUTPUT/f'motion-qa-sdk-{kind}.log').open('xb') as stream:
            subprocess.run([str(program),'@'+str(BUILD/response)],cwd=ENGINE_WORKING,env=environment,stdout=stream,
                stderr=subprocess.STDOUT,check=True)
    new=digest(BUILD/'Sanctuary.exe')
    old=previous['binary_sha256']
    if new==old or any(digest(path)!=sha for path,sha in held.items()):
        raise RuntimeError('The derived audit did not change, or a protected build input was modified')
    packages={}
    for mode,source in package.PACKAGES.items():
        target=BUILD/mode/'Windows'
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('*.pdb'))
        shutil.copy2(BUILD/'Sanctuary.exe',target/package.BINARY)
        if package.pak_hashes(source)!=package.pak_hashes(target) or digest(target/package.BINARY)!=new:
            raise RuntimeError(f'Diagnostic copy does not match the original {mode} package content')
        packages[mode]=str(target)
    package.require_identity()
    write_json(OUTPUT/'motion-qa-identity.json',dict(binary=new,original_binary=old,packages=packages,build=str(BUILD),
        driver=digest(BUILD/DRIVER),sites={name:VIEWS[name] for name in MOTION_SITES},
        held_inputs={str(path):sha for path,sha in held.items()},
        limits='Only these exact coordinates extend the opt-in native Development camera check. '
               'The original packages, saved assets and normal movement tests use the original executable.'))


if __name__=='__main__':
    build()
