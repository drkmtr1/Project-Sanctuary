#include "SanctuaryBeachTraverseSmoke.h"

#if !UE_BUILD_SHIPPING && !UE_BUILD_TEST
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
#include "SanctuaryFallRecoveryComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogSanctuaryBeachTraverse, Log, All);

namespace
{
    constexpr double RouteDurationS = 181.;
    constexpr double NominalWalkSpeedCmS = 450.;
    constexpr double SteeringLookAheadM = 2.30;

    struct FRouteSegment
    {
        FVector2D Start;
        FVector2D Delta;
        double StartStation;
        double Length;
    };

    struct FRouteFrame
    {
        double WallSeconds;
        double GameSeconds;
        FVector2D Position;
        double FeetZ;
        double Station;
        double CrossTrack;
        int32 Recoveries;
        bool bGrounded;
        bool bUnavailable;
    };

    bool ReadFiniteCsvNumbers(const FString& Line, TArray<double>& Out)
    {
        TArray<FString> Fields;
        Line.ParseIntoArray(Fields, TEXT(","), false);
        Out.Reset();
        for (const FString& Field : Fields)
        {
            double Value;
            if (!LexTryParseString(Value, *Field) || !FMath::IsFinite(Value))
            {
                return false;
            }
            Out.Add(Value);
        }
        return true;
    }

    class FBeachTraverseSmoke
    {
    public:
        void Start(const FString& RouteFile, FString InOutput)
        {
            Output = MoveTemp(InOutput);
            if (Output.IsEmpty() || IFileManager::Get().FileExists(*Output) || !LoadRoute(RouteFile))
            {
                Finish(false, TEXT("A valid certified route and unused CSV output are required."));
                return;
            }
            StartupWall = FPlatformTime::Seconds();
            TickHandle = FWorldDelegates::OnWorldPostActorTick.AddRaw(this, &FBeachTraverseSmoke::Tick);
            CleanupHandle = FWorldDelegates::OnWorldCleanup.AddRaw(this, &FBeachTraverseSmoke::WorldCleanup);
        }

        void Stop()
        {
            FWorldDelegates::OnWorldPostActorTick.Remove(TickHandle);
            FWorldDelegates::OnWorldCleanup.Remove(CleanupHandle);
        }

    private:
        bool LoadRoute(const FString& Path)
        {
            TArray<FString> Lines;
            if (!FFileHelper::LoadFileToStringArray(Lines, *Path) || Lines.Num() < 4 || Lines.Num() > 1026 ||
                Lines[0] != TEXT("SANCTUARY_TRAVERSE_V1"))
            {
                return false;
            }
            TArray<double> Values;
            if (!ReadFiniteCsvNumbers(Lines[1], Values) || Values.Num() != 3)
            {
                return false;
            }
            StartGroundZ = Values[0];
            MaxCenterOffset = Values[1];
            DryFeetZ = Values[2];
            if (MaxCenterOffset < .10 || MaxCenterOffset > 2. || StartGroundZ <= DryFeetZ)
            {
                return false;
            }
            TArray<FVector2D> Points;
            for (int32 i = 2; i < Lines.Num(); ++i)
            {
                if (!ReadFiniteCsvNumbers(Lines[i], Values) || Values.Num() != 2 ||
                    FMath::Abs(Values[0]) > 10000. || FMath::Abs(Values[1]) > 10000.)
                {
                    return false;
                }
                Points.Emplace(Values[0], Values[1]);
            }
            for (int32 i = 1; i < Points.Num(); ++i)
            {
                const FVector2D Delta = Points[i] - Points[i - 1];
                const double Length = Delta.Length();
                if (Length <= .01)
                {
                    return false;
                }
                Segments.Add({ Points[i - 1], Delta, TotalLength, Length });
                TotalLength += Length;
            }
            return TotalLength >= RouteDurationS * NominalWalkSpeedCmS / 100. + 6.;
        }

        void WorldCleanup(UWorld* World, bool, bool)
        {
            if (bPlaced && World == TestWorld.Get())
            {
                Finish(false, TEXT("The test world was cleaned up before the traverse completed."));
            }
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
            if (bPlaced && (World != TestWorld.Get() || !Pawn || Pawn != TestPawn.Get()))
            {
                Finish(false, TEXT("The test world or pawn changed."));
                return;
            }
            if (!World->GetMapName().EndsWith(TEXT("L_BeachPreview")) || !Pawn)
            {
                if (Now - StartupWall > 45.)
                {
                    Finish(false, TEXT("The expected daytime beach and local pawn did not start."));
                }
                return;
            }
            USanctuaryFallRecoveryComponent* Recovery = Pawn->FindComponentByClass<USanctuaryFallRecoveryComponent>();
            const UCharacterMovementComponent* Movement = Pawn->GetCharacterMovement();
            if (!Recovery || !Movement || !FMath::IsNearlyEqual(Movement->MaxWalkSpeed, NominalWalkSpeedCmS))
            {
                Finish(false, TEXT("The expected trial pawn and normal walk speed are required."));
                return;
            }
            if (!bPlaced)
            {
                const FVector2D XY = Segments[0].Start;
                bPlaced = Pawn->TeleportTo(FVector(XY.X * 100., -XY.Y * 100., (StartGroundZ + 2.) * 100.),
                    Pawn->GetActorRotation());
                if (!bPlaced)
                {
                    Finish(false, TEXT("Could not place the pawn at the certified start."));
                    return;
                }
                TestWorld = World;
                TestPawn = Pawn;
                PlacedAt = Now;
                Frames.Reserve(24000);
                return;
            }
            const FVector LocationCm = Pawn->GetActorLocation();
            const FVector2D Position(LocationCm.X / 100., -LocationCm.Y / 100.);
            const double FeetZ = (LocationCm.Z - Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) / 100.;
            const bool bGrounded = Movement->IsMovingOnGround();
            if (!bWalking)
            {
                if (Recovery->RecoveryCount || Recovery->bRecoveryUnavailable || Now - PlacedAt > 6.)
                {
                    Finish(false, TEXT("The starting position did not ground cleanly."));
                    return;
                }
                if (Now - PlacedAt < 1. || !bGrounded)
                {
                    return;
                }
                if (FVector2D::Distance(Position, Segments[0].Start) > .05)
                {
                    Finish(false, TEXT("The starting position differs from the route."));
                    return;
                }
                bWalking = true;
                WalkWallStart = Now;
                WalkGameStart = World->GetTimeSeconds();
            }
            const double WallSeconds = Now - WalkWallStart;
            const double GameSeconds = World->GetTimeSeconds() - WalkGameStart;
            const double PreviousStation = Station;
            double CrossTrack = TNumericLimits<double>::Max();
            for (const FRouteSegment& Segment : Segments)
            {
                if (Segment.StartStation + Segment.Length < PreviousStation - 4.)
                {
                    continue;
                }
                if (Segment.StartStation > PreviousStation + 15.)
                {
                    break;
                }
                const double U = FMath::Clamp(FVector2D::DotProduct(Position - Segment.Start, Segment.Delta) /
                    FMath::Square(Segment.Length), 0., 1.);
                const double Error = FVector2D::Distance(Position, Segment.Start + Segment.Delta * U);
                if (Error < CrossTrack)
                {
                    CrossTrack = Error;
                    Station = Segment.StartStation + Segment.Length * U;
                }
            }
            if (!Frames.IsEmpty())
            {
                Distance += FVector2D::Distance(Frames.Last().Position, Position);
                ReverseDistance += FMath::Max(0., PreviousStation - Station);
            }
            Frames.Add({ WallSeconds, GameSeconds, Position, FeetZ, Station, CrossTrack, Recovery->RecoveryCount,
                bGrounded, Recovery->bRecoveryUnavailable });
            if (Recovery->RecoveryCount || Recovery->bRecoveryUnavailable || !bGrounded ||
                FeetZ <= DryFeetZ || CrossTrack > MaxCenterOffset)
            {
                Finish(false, TEXT("A sample detected recovery, lost ground contact, wet feet, or a corridor departure."));
                return;
            }
            if (WallSeconds >= RouteDurationS && GameSeconds >= RouteDurationS)
            {
                const bool bPassed = Distance >= 4.2 * RouteDurationS && Station >= Distance * .975 && ReverseDistance < 2.;
                Finish(bPassed, bPassed ? TEXT("Completed the native one-way dry traverse in the same world.")
                    : TEXT("Duration passed without the expected one-way travel."));
                return;
            }
            if (Station >= TotalLength - 5.)
            {
                Finish(false, TEXT("Reached the end of the corridor before the requested duration."));
                return;
            }
            const double TargetStation = Station + SteeringLookAheadM;
            for (const FRouteSegment& Segment : Segments)
            {
                if (TargetStation <= Segment.StartStation + Segment.Length)
                {
                    const FVector2D Target = Segment.Start + Segment.Delta *
                        ((TargetStation - Segment.StartStation) / Segment.Length);
                    const FVector2D Dir = (Target - Position).GetSafeNormal();
                    if (!Dir.IsNearlyZero())
                    {
                        Controller->SetControlRotation(FRotator(-4., FMath::RadiansToDegrees(FMath::Atan2(-Dir.Y, Dir.X)), 0.));
                        Pawn->AddMovementInput(FVector(Dir.X, -Dir.Y, 0.));
                    }
                    break;
                }
            }
        }

        void Finish(bool bPassed, const TCHAR* Message)
        {
            Stop();
            if (!Output.IsEmpty() && !IFileManager::Get().FileExists(*Output))
            {
                FString Csv = TEXT("wall_s,world_s,east_m,north_m,capsule_bottom_z_m,grounded,recoveries,unavailable,route_station_m,route_offset_m\n");
                for (const FRouteFrame& Frame : Frames)
                {
                    Csv.Appendf(TEXT("%.6f,%.6f,%.6f,%.6f,%.6f,%d,%d,%d,%.6f,%.6f\n"), Frame.WallSeconds, Frame.GameSeconds,
                        Frame.Position.X, Frame.Position.Y, Frame.FeetZ, Frame.bGrounded, Frame.Recoveries, Frame.bUnavailable,
                        Frame.Station, Frame.CrossTrack);
                }
                if (!FFileHelper::SaveStringToFile(Csv, *Output, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
                {
                    bPassed = false;
                    UE_LOG(LogSanctuaryBeachTraverse, Error, TEXT("Could not write traverse samples."));
                }
            }
            UE_LOG(LogSanctuaryBeachTraverse, Display, TEXT("%s: %s | samples=%d distance_m=%.3f forward_m=%.3f reverse_m=%.3f"),
                bPassed ? TEXT("PASS") : TEXT("FAIL"), Message, Frames.Num(), Distance, Station, ReverseDistance);
            FPlatformMisc::RequestExitWithStatus(false, bPassed ? 0 : 1);
        }

        TArray<FRouteSegment> Segments;
        TArray<FRouteFrame> Frames;
        TWeakObjectPtr<UWorld> TestWorld;
        TWeakObjectPtr<ACharacter> TestPawn;
        FDelegateHandle TickHandle;
        FDelegateHandle CleanupHandle;
        FString Output;
        double TotalLength = 0.;
        double StartGroundZ = 0.;
        double MaxCenterOffset = 0.;
        double DryFeetZ = 0.;
        double StartupWall = 0.;
        double PlacedAt = 0.;
        double WalkWallStart = 0.;
        double WalkGameStart = 0.;
        double Station = 0.;
        double Distance = 0.;
        double ReverseDistance = 0.;
        bool bPlaced = false;
        bool bWalking = false;
    };

    TUniquePtr<FBeachTraverseSmoke> ActiveTraverse;
}

void StartSanctuaryBeachTraverseSmoke()
{
    FString Route;
    if (FParse::Value(FCommandLine::Get(), TEXT("SanctuaryBeachTraverse="), Route))
    {
        FString Output;
        FParse::Value(FCommandLine::Get(), TEXT("SanctuaryBeachTraverseReport="), Output);
        ActiveTraverse = MakeUnique<FBeachTraverseSmoke>();
        ActiveTraverse->Start(Route, MoveTemp(Output));
    }
}

void StopSanctuaryBeachTraverseSmoke()
{
    if (ActiveTraverse)
    {
        ActiveTraverse->Stop();
        ActiveTraverse.Reset();
    }
}
#endif
