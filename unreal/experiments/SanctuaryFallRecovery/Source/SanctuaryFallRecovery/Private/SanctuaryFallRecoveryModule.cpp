#include "Modules/ModuleManager.h"

#if !UE_BUILD_SHIPPING && !UE_BUILD_TEST
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "SanctuaryBeachTraverseSmoke.h"
#include "SanctuaryBeachVisualAudit.h"
#include "SanctuaryFallRecoveryComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogSanctuaryRecoverySmoke, Log, All);
#endif

class FSanctuaryFallRecoveryModule : public IModuleInterface
{
#if !UE_BUILD_SHIPPING && !UE_BUILD_TEST
    virtual void StartupModule() override
    {
        if (FParse::Param(FCommandLine::Get(), TEXT("SanctuaryRecoverySmokeTest")))
        {
            SmokeTick = FWorldDelegates::OnWorldPostActorTick.AddRaw(this, &FSanctuaryFallRecoveryModule::RunSmokeTest);
        }
        else if (!StartSanctuaryBeachVisualAudit())
        {
            StartSanctuaryBeachTraverseSmoke();
        }
    }

    virtual void ShutdownModule() override
    {
        FWorldDelegates::OnWorldPostActorTick.Remove(SmokeTick);
        StopSanctuaryBeachTraverseSmoke();
        StopSanctuaryBeachVisualAudit();
    }

    void RunSmokeTest(UWorld* World, ELevelTick, float DeltaTime)
    {
        if (!World->IsGameWorld() || World->WorldType == EWorldType::PIE || World->GetNetMode() != NM_Standalone ||
            !World->GetMapName().EndsWith(TEXT("L_BeachPreview")))
        {
            return;
        }
        APlayerController* Player = World->GetFirstPlayerController();
        ACharacter* Pawn = Player ? Cast<ACharacter>(Player->GetPawn()) : nullptr;
        if (!Pawn)
        {
            return;
        }
        USanctuaryFallRecoveryComponent* Recovery = Pawn->FindComponentByClass<USanctuaryFallRecoveryComponent>();
        if (!Recovery)
        {
            Finish(false, TEXT("The packaged pawn does not contain the recovery component."));
            return;
        }
        if (!TestPawn.IsValid())
        {
            TestPawn = Pawn;
            const bool bPlaced = Pawn->TeleportTo(FVector(-105300.0, -71330.0, 450.0), Pawn->GetActorRotation());
            if (!bPlaced)
            {
                Finish(false, TEXT("Could not reach the known west-coast test start."));
            }
            return;
        }
        if (TestPawn.Get() != Pawn)
        {
            Finish(false, TEXT("The pawn or world restarted during the unsupported fall."));
            return;
        }
        Elapsed += DeltaTime;
        const bool bGrounded = Pawn->GetCharacterMovement()->IsMovingOnGround();
        if (Elapsed <= 1.0f)
        {
            bGroundedBeforeApproach |= bGrounded;
            return;
        }
        if (!bGrounded && AirborneAt < 0.0f)
        {
            AirborneAt = Elapsed;
        }
        if (Recovery->RecoveryCount == 1 && RecoveredAt < 0.0f)
        {
            RecoveredAt = Elapsed;
        }
        if (Elapsed < 4.0f)
        {
            Pawn->AddMovementInput(FVector(0.0, -1.0, 0.0));
            if (RecoveredAt > 0.0f &&
                (!Recovery->bAwaitingMovementRelease ||
                 FVector::DistSquared2D(Pawn->GetActorLocation(), Recovery->LastRecoveryTo) > FMath::Square(8.0)))
            {
                Finish(false, TEXT("The held input escaped the release latch after recovery."));
            }
        }
        else if (Elapsed >= 4.60f)
        {
            Pawn->AddMovementInput(FVector(0.0, 1.0, 0.0));
        }
        if (Elapsed >= 5.85f)
        {
            const double WalkedCm = Pawn->GetActorLocation().Y - Recovery->LastRecoveryTo.Y;
            const bool bPassed = bGroundedBeforeApproach && bGrounded && AirborneAt >= 0.0f &&
                RecoveredAt > AirborneAt && RecoveredAt - AirborneAt < 1.2f &&
                Recovery->RecoveryCount == 1 && !Recovery->bAwaitingMovementRelease &&
                !Recovery->bLastRecoveryUsedPlayerStart && !Recovery->bRecoveryUnavailable && WalkedCm > 100.0;
            UE_LOG(LogSanctuaryRecoverySmoke, Display, TEXT("grounded=%d stable_start=%d recoveries=%d airborne=%.3f rescue=%.3f resumed_walk_cm=%.1f"),
                bGrounded, bGroundedBeforeApproach, Recovery->RecoveryCount, AirborneAt, RecoveredAt, WalkedCm);
            Finish(bPassed, bPassed ? TEXT("Native unsupported-fall recovery completed in the same world.")
                                   : TEXT("Unexpected recovery timing, destination, or post-release movement."));
        }
    }

    void Finish(bool bPassed, const TCHAR* Message)
    {
        FWorldDelegates::OnWorldPostActorTick.Remove(SmokeTick);
        UE_LOG(LogSanctuaryRecoverySmoke, Display, TEXT("%s: %s"), bPassed ? TEXT("PASS") : TEXT("FAIL"), Message);
        FPlatformMisc::RequestExitWithStatus(false, bPassed ? 0 : 1);
    }

    FDelegateHandle SmokeTick;
    TWeakObjectPtr<ACharacter> TestPawn;
    float Elapsed = 0.0f;
    float AirborneAt = -1.0f;
    float RecoveredAt = -1.0f;
    bool bGroundedBeforeApproach = false;
#endif
};

IMPLEMENT_MODULE(FSanctuaryFallRecoveryModule, SanctuaryFallRecovery)
