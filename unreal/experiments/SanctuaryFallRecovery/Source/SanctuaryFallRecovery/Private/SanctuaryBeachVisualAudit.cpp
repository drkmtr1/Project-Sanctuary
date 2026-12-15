#include "SanctuaryBeachVisualAudit.h"

#if !UE_BUILD_SHIPPING && !UE_BUILD_TEST
#include "Algo/AllOf.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "SanctuaryFallRecoveryComponent.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogSanctuaryBeachVisualAudit, Log, All);

namespace
{
    struct FAuditView
    {
        FString Name;
        FVector Centre;
        FRotator Rotation;
    };

    class FBeachVisualAudit
    {
    public:
        void Start(const FString& Plan, FString InOutput)
        {
            Output = MoveTemp(InOutput);
            TArray<FString> Lines;
            if (Output.IsEmpty() || !FPaths::DirectoryExists(Output) ||
                !FFileHelper::LoadFileToStringArray(Lines, *Plan) || Lines.Num() < 2 || Lines.Num() > 25 ||
                Lines[0] != TEXT("SANCTUARY_VISUAL_V1"))
            {
                Finish(false, TEXT("Expected a valid plan and existing output directory."));
                return;
            }
            for (int32 Index = 1; Index < Lines.Num(); ++Index)
            {
                TArray<FString> Fields;
                Lines[Index].ParseIntoArray(Fields, TEXT(","), false);
                if (Fields.Num() != 6 || Fields[0].IsEmpty() ||
                    !Algo::AllOf(Fields[0], [](TCHAR C) { return FChar::IsAlnum(C) || C == '-' || C == '_'; }))
                {
                    Finish(false, TEXT("Expected simple names and five numbers per view."));
                    return;
                }
                double Params[5];
                for (int32 Column = 0; Column < UE_ARRAY_COUNT(Params); ++Column)
                {
                    if (!LexTryParseString(Params[Column], *Fields[Column + 1]) || !FMath::IsFinite(Params[Column]))
                    {
                        Finish(false, TEXT("Expected finite view coordinates and rotation."));
                        return;
                    }
                }
                if (FMath::Abs(Params[0]) > 3000. || FMath::Abs(Params[1]) > 3000. || Params[2] < 1. ||
                    Params[2] > 15. || Params[3] < 0. || Params[3] >= 360. || FMath::Abs(Params[4]) > 45. ||
                    Views.ContainsByPredicate([&Fields](const FAuditView& View) { return View.Name.Equals(Fields[0], ESearchCase::IgnoreCase); }) ||
                    FPaths::FileExists(Output / (Fields[0] + TEXT(".png"))))
                {
                    Finish(false, TEXT("View is out of bounds or its name is already used."));
                    return;
                }
                Views.Add({Fields[0], FVector(Params[0] * 100., -Params[1] * 100., (Params[2] + 1.40) * 100.),
                    FRotator(Params[4], Params[3], 0.)});
            }
            StartedAt = FPlatformTime::Seconds();
            TickHandle = FWorldDelegates::OnWorldPostActorTick.AddRaw(this, &FBeachVisualAudit::Tick);
        }

        void Stop()
        {
            FWorldDelegates::OnWorldPostActorTick.Remove(TickHandle);
        }

    private:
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
                if (CurrentView > 0 || Now - StartedAt > 45.)
                {
                    Finish(false, TEXT("The packaged daytime map and camera are required."));
                }
                return;
            }
            const USanctuaryFallRecoveryComponent* Recovery = Pawn->FindComponentByClass<USanctuaryFallRecoveryComponent>();
            if (!Recovery || Recovery->RecoveryCount || Recovery->bRecoveryUnavailable ||
                (TestWorld.IsValid() && (World != TestWorld.Get() || Pawn != TestPawn.Get())))
            {
                Finish(false, TEXT("The world or pawn changed, or recovery interrupted the audit."));
                return;
            }
            const FAuditView& View = Views[CurrentView];
            const FString ImagePath = Output / (View.Name + TEXT(".png"));
            UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement();
            if (PlacedAt == 0.)
            {
                Movement->StopMovementImmediately();
                if (!Pawn->TeleportTo(View.Centre, Pawn->GetActorRotation()))
                {
                    Finish(false, TEXT("A certified view could not be placed."));
                    return;
                }
                TestWorld = World;
                TestPawn = Pawn;
                Controller->SetControlRotation(View.Rotation);
                PlacedAt = Now;
                return;
            }
            if (Now - PlacedAt > 18.)
            {
                Finish(false, TEXT("A view did not settle or produce a screenshot."));
                return;
            }
            if (bImageRequested)
            {
                if (!FScreenshotRequest::IsScreenshotRequested() && IFileManager::Get().FileSize(*ImagePath) > 1000)
                {
                    ++CurrentView;
                    PlacedAt = 0.;
                    bImageRequested = false;
                    if (CurrentView == Views.Num())
                    {
                        Finish(true, TEXT("Saved each planned grounded screenshot."));
                    }
                }
                return;
            }
            if (Now - PlacedAt < (CurrentView == 0 ? 6. : 2.5) || !Movement->IsMovingOnGround())
            {
                return;
            }
            const APlayerCameraManager* Camera = Controller->PlayerCameraManager;
            const FVector PawnLocation = Pawn->GetActorLocation();
            const FVector Eye = Camera->GetCameraLocation();
            const FRotator CameraRotation = Camera->GetCameraRotation();
            const double FeetZ = (PawnLocation.Z - Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) / 100.;
            const double EyeHeight = Eye.Z / 100. - FeetZ;
            if (FVector::Dist2D(PawnLocation, View.Centre) > 5. || FeetZ <= .92125 ||
                EyeHeight < 1.2 || EyeHeight > 2.1 ||
                FMath::Abs(FMath::FindDeltaAngleDegrees(CameraRotation.Yaw, View.Rotation.Yaw)) > .25 ||
                FMath::Abs(FMath::FindDeltaAngleDegrees(CameraRotation.Pitch, View.Rotation.Pitch)) > .25)
            {
                Finish(false, TEXT("Grounded camera geometry differs from the planned view."));
                return;
            }
            UE_LOG(LogSanctuaryBeachVisualAudit, Display,
                TEXT("VIEW %s E=%.3f N=%.3f feet=%.3f eye=%.3f azimuth=%.3f pitch=%.3f fov=%.3f world=%.3f"),
                *View.Name, Eye.X / 100., -Eye.Y / 100., FeetZ, EyeHeight, FRotator::ClampAxis(CameraRotation.Yaw),
                CameraRotation.Pitch, Camera->GetFOVAngle(), World->GetTimeSeconds());
            FScreenshotRequest::RequestScreenshot(ImagePath, false, false, false, FIntRect(), true);
            bImageRequested = true;
        }

        void Finish(bool bPassed, const TCHAR* Message)
        {
            Stop();
            UE_LOG(LogSanctuaryBeachVisualAudit, Display, TEXT("%s: %s"), bPassed ? TEXT("PASS") : TEXT("FAIL"), Message);
            FPlatformMisc::RequestExitWithStatus(false, bPassed ? 0 : 1);
        }

        TArray<FAuditView> Views;
        FString Output;
        TWeakObjectPtr<UWorld> TestWorld;
        TWeakObjectPtr<ACharacter> TestPawn;
        FDelegateHandle TickHandle;
        int32 CurrentView = 0;
        double StartedAt = 0.;
        double PlacedAt = 0.;
        bool bImageRequested = false;
    };

    TUniquePtr<FBeachVisualAudit> ActiveAudit;
}

bool StartSanctuaryBeachVisualAudit()
{
    FString Plan;
    if (!FParse::Value(FCommandLine::Get(), TEXT("SanctuaryBeachVisualAudit="), Plan))
    {
        return false;
    }
    FString Output;
    FParse::Value(FCommandLine::Get(), TEXT("SanctuaryBeachVisualOutput="), Output);
    ActiveAudit = MakeUnique<FBeachVisualAudit>();
    ActiveAudit->Start(Plan, MoveTemp(Output));
    return true;
}

void StopSanctuaryBeachVisualAudit()
{
    if (ActiveAudit)
    {
        ActiveAudit->Stop();
        ActiveAudit.Reset();
    }
}
#endif
