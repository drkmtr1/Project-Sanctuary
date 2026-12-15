#if !UE_BUILD_SHIPPING && !UE_BUILD_TEST

#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "SanctuaryFallRecoveryComponent.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogSanctuarySandTurn, Log, All);

namespace
{
    constexpr double FirstTurnAt = 1.;
    constexpr double SecondTurnAt = 7.;
    constexpr double TurnLength = 1.75;
    constexpr double EndAt = 13.;
    constexpr double SampleInterval = .25;
    const FRotator Inland(-43., 87., 0.);
    const FRotator Seaward(-12., 267., 0.);
    const FVector SandAuditPawnStart(12790., -4085.7, 311.9);

    FRotator RotationAt(double Time)
    {
        const double Out = FMath::Clamp((Time - FirstTurnAt) / TurnLength, 0., 1.);
        const double Back = FMath::Clamp((Time - SecondTurnAt) / TurnLength, 0., 1.);
        return FMath::Lerp(Inland, Seaward, Out - Back);
    }

    class FSandTurnAudit
    {
    public:
        void Start(FString InOutput)
        {
            Output = MoveTemp(InOutput);
            if (Output.IsEmpty() || !FPaths::DirectoryExists(Output) ||
                IFileManager::Get().FileExists(*(Output / TEXT("frame-000.png"))))
            {
                Finish(false, TEXT("A fresh local output directory is required."));
                return;
            }
            Started = FPlatformTime::Seconds();
            TickHandle = FWorldDelegates::OnWorldPostActorTick.AddRaw(this, &FSandTurnAudit::Tick);
        }

        void Stop()
        {
            FWorldDelegates::OnWorldPostActorTick.Remove(TickHandle);
        }

    private:
        void Finish(bool Passed, const TCHAR* Message)
        {
            Stop();
            UE_LOG(LogSanctuarySandTurn, Display, TEXT("%s: %s"), Passed ? TEXT("PASS") : TEXT("FAIL"), Message);
            FPlatformMisc::RequestExitWithStatus(false, Passed ? 0 : 1);
        }

        void Tick(UWorld* World, ELevelTick, float)
        {
            if (!World->IsGameWorld() || World->WorldType == EWorldType::PIE || World->GetNetMode() != NM_Standalone)
            {
                return;
            }
            const double Now = FPlatformTime::Seconds();
            APlayerController* Controller = World->GetFirstPlayerController();
            ACharacter* Pawn = Controller ? Cast<ACharacter>(Controller->GetPawn()) : nullptr;
            if (!Pawn || !Controller->PlayerCameraManager || !World->GetMapName().EndsWith(TEXT("L_BeachPreview")))
            {
                if (Now - Started > 60. || Placed != 0.)
                {
                    Finish(false, TEXT("Expected the standalone daytime map, camera and pawn."));
                }
                return;
            }
            const USanctuaryFallRecoveryComponent* Recovery = Pawn->FindComponentByClass<USanctuaryFallRecoveryComponent>();
            if (!Recovery || Recovery->RecoveryCount || Recovery->bRecoveryUnavailable ||
                (Placed != 0. && (World != AuditWorld.Get() || Pawn != AuditPawn.Get())))
            {
                Finish(false, TEXT("Recovery, world or pawn replacement interrupted camera test."));
                return;
            }
            UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement();
            if (Placed == 0.)
            {
                const IConsoleVariable* Exposure = IConsoleManager::Get().FindConsoleVariable(TEXT("r.EyeAdaptationQuality"));
                const IConsoleVariable* Waves = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Water.OverrideWavesTime"));
                if (!Exposure || Exposure->GetInt() < 1 || !Waves || Waves->GetFloat() >= 0.)
                {
                    Finish(false, TEXT("Expected normal eye adaptation and live waves."));
                    return;
                }
                UE_LOG(LogSanctuarySandTurn, Display, TEXT("ADAPTATION %d WAVE_OVERRIDE %.1f"), Exposure->GetInt(), Waves->GetFloat());
                Movement->StopMovementImmediately();
                if (!Pawn->TeleportTo(SandAuditPawnStart, Pawn->GetActorRotation()))
                {
                    Finish(false, TEXT("Could not place camera at the certified shore site."));
                    return;
                }
                AuditWorld = World;
                AuditPawn = Pawn;
                Controller->SetControlRotation(Inland);
                Placed = Now;
                return;
            }
            if (Now - Placed < 7.)
            {
                return;
            }
            const FVector Position = Pawn->GetActorLocation();
            const double Feet = (Position.Z - Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) / 100.;
            if (!Movement->IsMovingOnGround() || FVector::Dist2D(Position, SandAuditPawnStart) > 5.
                || FMath::Abs(Feet - 1.719) > .08)
            {
                Finish(false, TEXT("The camera pawn left its certified dry ground."));
                return;
            }
            const double Elapsed = Now - Placed - 7.;
            Controller->SetControlRotation(RotationAt(Elapsed));
            if (!Pending.IsEmpty() && !FScreenshotRequest::IsScreenshotRequested() &&
                IFileManager::Get().FileSize(*Pending) > 1000)
            {
                Pending.Reset();
            }
            if (Elapsed >= EndAt && Pending.IsEmpty())
            {
                Finish(MaxGap < .5 && Samples >= 47, TEXT("Checked the grounded turn and exposure samples."));
                return;
            }
            if (Elapsed > EndAt + 5.)
            {
                Finish(false, TEXT("Screenshot request did not complete."));
                return;
            }
            if (Elapsed < EndAt && Pending.IsEmpty() && Elapsed >= Samples * SampleInterval)
            {
                const APlayerCameraManager* Camera = Controller->PlayerCameraManager;
                const FRotator Actual = Camera->GetCameraRotation();
                MaxGap = Samples == 0 ? 0. : FMath::Max(MaxGap, Elapsed - LastSample);
                LastSample = Elapsed;
                Pending = Output / FString::Printf(TEXT("frame-%03d.png"), Samples);
                UE_LOG(LogSanctuarySandTurn, Display,
                    TEXT("FRAME %03d time=%.4f world=%.4f yaw=%.3f pitch=%.3f feet=%.5f"),
                    Samples, Elapsed, World->GetTimeSeconds(), FRotator::ClampAxis(Actual.Yaw), Actual.Pitch, Feet);
                FScreenshotRequest::RequestScreenshot(Pending, false, false, false, FIntRect(), true);
                ++Samples;
            }
        }

        FString Output;
        FString Pending;
        TWeakObjectPtr<UWorld> AuditWorld;
        TWeakObjectPtr<ACharacter> AuditPawn;
        FDelegateHandle TickHandle;
        double Started = 0.;
        double Placed = 0.;
        double LastSample = 0.;
        double MaxGap = 0.;
        int32 Samples = 0;
    };

    TUniquePtr<FSandTurnAudit> SandTurnAudit;
}

bool StartSanctuarySandTurnAudit()
{
    FString Path;
    if (!FParse::Value(FCommandLine::Get(), TEXT("SanctuarySandTurnAudit="), Path))
    {
        return false;
    }
    SandTurnAudit = MakeUnique<FSandTurnAudit>();
    SandTurnAudit->Start(MoveTemp(Path));
    return true;
}

void StopSanctuarySandTurnAudit()
{
    if (SandTurnAudit)
    {
        SandTurnAudit->Stop();
        SandTurnAudit.Reset();
    }
}
#endif
