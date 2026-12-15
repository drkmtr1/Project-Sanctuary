"""Add an opt-in fixed-pose live-water mode to the existing Development capture driver."""

import argparse
from pathlib import Path
import re
import shutil

from build_m01_exposure_turn_audit import DEVELOPMENT, DRIVER, MODULE, TOOLCHAIN, WINDOWS_SDK, execute, quote, replace_once
from stage_m01_daylight_50 import read_json, write_json
from stage_m01_fine_sand_exposure import GAME, OUTPUT as EXPOSURE, SOURCE as LINK_SOURCE
from stage_m01_central_shore import OUTPUT, SOURCE, TARGET, guard, route


POSE = '''
            FString Pose;
            if (FParse::Value(FCommandLine::Get(), TEXT("SanctuaryShorePose="), Pose, false))
            {
                TArray<FString> Fields;
                Pose.ParseIntoArray(Fields, TEXT(","), false);
                if (Fields.Num() != 5 || Fields.ContainsByPredicate([](const FString& Field) { return !Field.IsNumeric(); }))
                {
                    bInvalidShorePose = true;
                }
                else
                {
                    const double E = FCString::Atod(*Fields[0]);
                    const double N = FCString::Atod(*Fields[1]);
                    const double Z = FCString::Atod(*Fields[2]);
                    const double Heading = FCString::Atod(*Fields[3]);
                    const double Pitch = FCString::Atod(*Fields[4]);
                    bInvalidShorePose = FMath::Abs(E)>500. || FMath::Abs(N)>300. || Z<0. || Z>20. ||
                        Heading<0. || Heading>=360. || Pitch<-85. || Pitch>85.;
                    ShorePosition = FVector(E*100., -N*100., Z*100.);
                    ShoreRotation = FRotator(Pitch, Heading-90., 0.);
                    bShorePose = true;
                }
            }
'''

PLACE = '''
                if (bShorePose)
                {
                    Pawn->SetActorEnableCollision(false);
                    Movement->SetMovementMode(MOVE_Flying);
                    if (!Pawn->SetActorLocation(ShorePosition, false, nullptr, ETeleportType::TeleportPhysics))
                    {
                        Finish(false, TEXT("Could not place the isolated shoreline camera."));
                        return;
                    }
                }
                else if (!Pawn->TeleportTo(SandAuditPawnStart, Pawn->GetActorRotation()))
'''

CHECK = '''
            if (bShorePose && (Movement->MovementMode != MOVE_Flying ||
                FVector::Dist(Position, ShorePosition) > .5))
            {
                Finish(false, TEXT("The test camera lost its fixed shoreline pose."));
                return;
            }
'''

SAMPLE = '''
                if (bShorePose)
                {
                    const FVector Eye = Camera->GetCameraLocation();
                    if (FMath::Abs(FMath::FindDeltaAngleDegrees(Actual.Yaw, ShoreRotation.Yaw)) > .05 ||
                        FMath::Abs(FMath::FindDeltaAngleDegrees(Actual.Pitch, ShoreRotation.Pitch)) > .05)
                    {
                        Finish(false, TEXT("The fixed shoreline camera rotation drifted."));
                        return;
                    }
                    UE_LOG(LogSanctuarySandTurn, Display, TEXT("POSE %03d E=%.5f N=%.5f eye=%.5f fov=%.3f"),
                        Samples, Eye.X/100., -Eye.Y/100., Eye.Z/100., Camera->GetFOVAngle());
                }
'''


def camera_driver(source):
    replacements = (
        ('            Started = FPlatformTime::Seconds();', POSE+'            Started = FPlatformTime::Seconds();'),
        ('            UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement();',
         '            if (bInvalidShorePose)\n            {\n'
         '                Finish(false, TEXT("Expected five numeric E,N,Z,heading,pitch values within the test region."));\n'
         '                return;\n            }\n'
         '            UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement();'),
        ('                if (!Pawn->TeleportTo(SandAuditPawnStart, Pawn->GetActorRotation()))\n',PLACE),
        ('                Controller->SetControlRotation(Inland);',
         '                Controller->SetControlRotation(bShorePose ? ShoreRotation : Inland);'),
        ('            if (!Movement->IsMovingOnGround() || FVector::Dist2D(Position, SandAuditPawnStart) > 5.\n'
         '                || FMath::Abs(Feet - 1.719) > .08)',
         CHECK+'            if (!bShorePose && (!Movement->IsMovingOnGround() ||\n'
         '                FVector::Dist2D(Position, SandAuditPawnStart) > 5. || FMath::Abs(Feet - 1.719) > .08))'),
        ('            Controller->SetControlRotation(RotationAt(Elapsed));',
         '            Controller->SetControlRotation(bShorePose ? ShoreRotation : RotationAt(Elapsed));\n'
         '            const double End = bShorePose ? 15. : EndAt;\n'
         '            const double Interval = SampleInterval;'),
        ('Elapsed >= EndAt &&','Elapsed >= End &&'),
        ('Finish(MaxGap < .5 && Samples >= 47, TEXT("Checked the grounded turn and exposure samples."));',
         'UE_LOG(LogSanctuarySandTurn, Display, TEXT("CADENCE %d max_gap=%.4f"), Samples, MaxGap);\n'
         '                Finish(MaxGap < .5 && Samples >= (bShorePose ? 55 : 47), TEXT("Checked the packaged camera samples."));'),
        ('Elapsed > EndAt + 5.','Elapsed > End + 5.'),
        ('Elapsed < EndAt && Pending.IsEmpty() && Elapsed >= Samples * SampleInterval',
         'Elapsed < End && Pending.IsEmpty() && Elapsed >= Samples * Interval'),
        ('                MaxGap = Samples == 0', SAMPLE+'                MaxGap = Samples == 0'),
        ('        FString ExpectedMap;','        FString ExpectedMap;\n'
         '        bool bShorePose = false;\n        bool bInvalidShorePose = false;\n'
         '        FVector ShorePosition = FVector::ZeroVector;\n'
         '        FRotator ShoreRotation = FRotator::ZeroRotator;'),
    )
    for old,new in replacements:
        source = replace_once(source,old,new)
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='qa')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use a fresh simple build label')
    guard()
    digest = route.qa.digest
    prior = read_json(EXPOSURE/'qa-relink.json')
    source = SOURCE/DRIVER
    if digest(source)!=prior['finished_driver_sha256'] or digest(SOURCE/GAME)!=prior['binary_sha256']:
        raise RuntimeError('The morning-capable input executable or driver differs from the verified original')
    if not (WINDOWS_SDK/'mt.exe').is_file():
        raise RuntimeError('The SDK from the verified compiler inputs is unavailable')
    work = TARGET/'Intermediate/CentralShoreQA'/args.run
    if work.exists() or not work.resolve().is_relative_to(TARGET.resolve()):
        raise RuntimeError('Expected fresh compiler paths contained in the isolated clone')
    work.mkdir(parents=True)
    inherited = LINK_SOURCE/DEVELOPMENT
    unity = inherited/'SanctuaryFallRecovery'/MODULE
    compile_response = unity.with_suffix('.cpp.obj.rsp')
    link_response = inherited/'Sanctuary.exe.rsp'
    for path in (unity,compile_response,link_response):
        if digest(path)!=prior['source_inputs'][str(path)]:
            raise RuntimeError(f'The retained read-only build input changed: {path.name}')
    trial_driver = work/DRIVER.name
    trial_driver.write_text(camera_driver(source.read_text(encoding='utf-8')),encoding='utf-8')
    generated = work/MODULE
    generated.write_text(replace_once(unity.read_text(encoding='utf-8'),quote(LINK_SOURCE/DRIVER),quote(trial_driver)),
        encoding='utf-8')
    old_object = unity.with_suffix('.cpp.obj')
    new_object = work/old_object.name
    options = compile_response.read_text(encoding='utf-8')
    options = replace_once(options,quote(unity),quote(generated))
    options = replace_once(options,'/Fo'+quote(old_object),'/Fo'+quote(new_object))
    for flag,suffix in (('/experimental:log ','.cpp.sarif'),('/sourceDependencies ','.cpp.dep.json')):
        options = replace_once(options,flag+quote(unity.with_suffix(suffix)),flag+quote(generated.with_suffix(suffix)))
    response = work/'shore-compile.rsp'
    response.write_text(options,encoding='utf-8')
    execute('cl.exe',response,OUTPUT/f'{args.run}-compile.log')
    exe = work/Path(GAME).name
    symbols = exe.with_suffix('.pdb')
    options = link_response.read_text(encoding='utf-8')
    for old,new in ((quote(old_object),quote(new_object)),('/OUT:'+quote(LINK_SOURCE/GAME),'/OUT:'+quote(exe)),
                    ('/PDB:'+quote((LINK_SOURCE/GAME).with_suffix('.pdb')),'/PDB:'+quote(symbols))):
        options = replace_once(options,old,new)
    response = work/'shore-link.rsp'
    response.write_text(options,encoding='utf-8')
    execute('link.exe',response,OUTPUT/f'{args.run}-link.log')
    if not symbols.is_file() or digest(exe)==prior['binary_sha256']:
        raise RuntimeError('The new test-only binary and symbols were not emitted')
    shutil.copy2(trial_driver,TARGET/DRIVER)
    shutil.copy2(exe,TARGET/GAME)
    shutil.copy2(symbols,(TARGET/GAME).with_suffix('.pdb'))
    guard()
    output = OUTPUT/'qa-relink.json'
    if output.exists():
        output = OUTPUT/f'qa-relink-{args.run}.json'
    write_json(output,dict(binary_sha256=digest(exe),original_binary_sha256=prior['binary_sha256'],
        driver_sha256=digest(trial_driver),compiler=str(TOOLCHAIN/'cl.exe'),
        held_link_inputs=prior['source_inputs'],run=args.run))


if __name__=='__main__':
    main()
