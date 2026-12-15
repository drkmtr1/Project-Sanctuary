#include "SanctuaryFallRecoveryComponent.h"

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
DEFINE_LOG_CATEGORY_STATIC(LogSanctuaryFallRecovery, Log, All);

namespace
{
    constexpr float AnchorSpacingCm = 180.0f;
    constexpr float MaximumReturnDistanceCm = 6000.0f;
    constexpr float MinimumRetreatCm = 150.0f;
    constexpr float LandingLookAheadCm = 3000.0f;
    constexpr float MinimumDropCm = 175.0f;
    constexpr float MinimumFallingSeconds = 0.45f;
    constexpr float FloorSamplingInterval = 0.15f;
    constexpr float FallSamplingInterval = 0.10f;
    constexpr float ReleaseSeconds = 0.20f;
    constexpr int32 MaximumAnchors = 8;
}

USanctuaryFallRecoveryComponent::USanctuaryFallRecoveryComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void USanctuaryFallRecoveryComponent::BeginPlay()
{
    Super::BeginPlay();
    Character = Cast<ACharacter>(GetOwner());
    if (Character.IsValid())
    {
        Movement = Character->GetCharacterMovement();
    }
    if (Movement.IsValid())
    {
        // Read this frame's pending input and clear it before movement while releasing a recovery latch.
        Movement->AddTickPrerequisiteComponent(this);
    }
    else
    {
        SetComponentTickEnabled(false);
    }
}

void USanctuaryFallRecoveryComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (TickController.IsValid())
    {
        RemoveTickPrerequisiteActor(TickController.Get());
    }
    if (Movement.IsValid())
    {
        Movement->RemoveTickPrerequisiteComponent(this);
    }
    Super::EndPlay(EndPlayReason);
}

bool USanctuaryFallRecoveryComponent::IsSafeGroundedPosition(const FVector& Location) const
{
    const UCapsuleComponent* Capsule = Character->GetCapsuleComponent();
    const float Radius = Capsule->GetScaledCapsuleRadius();
    const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
    const ECollisionChannel Channel = Capsule->GetCollisionObjectType();
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryRecoveryAnchor), false, Character.Get());
    const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
    if (GetWorld()->OverlapBlockingTestByChannel(Location, Capsule->GetComponentQuat(), Channel,
        FCollisionShape::MakeCapsule(Radius, HalfHeight), Query, Response))
    {
        return false;
    }

    FFindFloorResult Floor;
    Movement->FindFloor(Location, Floor, false);
    if (!Floor.IsWalkableFloor() || !Floor.HitResult.GetComponent() ||
        Floor.HitResult.GetComponent()->Mobility != EComponentMobility::Static)
    {
        return false;
    }

    const FVector Feet = Location - FVector::UpVector * HalfHeight;
    const float Step = Movement->MaxStepHeight;
    // A full footprint test rejects a tiny ledge even when the character can perch on it.
    for (int32 Index = 0; Index < 8; ++Index)
    {
        const float Angle = Index * UE_PI / 4.0f;
        const FVector Offset = FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0f) * Radius * 0.95f;
        FHitResult Ground;
        if (!GetWorld()->LineTraceSingleByChannel(Ground, Feet + Offset + FVector::UpVector * Step,
                Feet + Offset - FVector::UpVector * (Step + 8.0f), Channel, Query, Response) ||
            !Movement->IsWalkable(Ground) || !Ground.GetComponent() ||
            Ground.GetComponent()->Mobility != EComponentMobility::Static)
        {
            return false;
        }
    }
    return true;
}

bool USanctuaryFallRecoveryComponent::HasSupportBelow(const FVector& Location) const
{
    const UCapsuleComponent* Capsule = Character->GetCapsuleComponent();
    const ECollisionChannel Channel = Capsule->GetCollisionObjectType();
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryRecoverySupport), false, Character.Get());
    const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
    const FVector Feet = Location - FVector::UpVector * (Capsule->GetScaledCapsuleHalfHeight() - 3.0f);
    const FVector Ahead = FVector(Movement->Velocity.X, Movement->Velocity.Y, 0.0f) * 0.20f;
    const float Side = Capsule->GetScaledCapsuleRadius() * 0.70f;
    const FVector Offsets[] = { FVector::ZeroVector, Ahead, FVector(Side, 0.0f, 0.0f),
        FVector(-Side, 0.0f, 0.0f), FVector(0.0f, Side, 0.0f), FVector(0.0f, -Side, 0.0f) };
    for (const FVector& Offset : Offsets)
    {
        FHitResult Hit;
        // Even steep terrain is support here. CharacterMovement still decides landing versus sliding.
        if (GetWorld()->LineTraceSingleByChannel(Hit, Feet + Offset,
                Feet + Offset - FVector::UpVector * LandingLookAheadCm, Channel, Query, Response) &&
            !Hit.bStartPenetrating && Hit.ImpactNormal.Z > 0.02)
        {
            return true;
        }
    }
    return false;
}

bool USanctuaryFallRecoveryComponent::RecoverToRecentGround(const FVector& Location)
{
    // A retreat from the departure is preferred, but a verified closer anchor can still work.
    for (const bool bRequireRetreat : { true, false })
    {
        for (int32 Index = SafePositions.Num() - 1; Index >= 0; --Index)
        {
            const FVector Anchor = SafePositions[Index];
            if (FVector::DistSquared(Location, Anchor) > FMath::Square(MaximumReturnDistanceCm) ||
                (bRequireRetreat && FVector::DistSquared2D(FallOrigin, Anchor) < FMath::Square(MinimumRetreatCm)) ||
                !IsSafeGroundedPosition(Anchor))
            {
                continue;
            }
            if (MoveToVerifiedRecoveryPosition(Location, Anchor, false))
            {
                return true;
            }
        }
    }
    return false;
}

bool USanctuaryFallRecoveryComponent::RecoverAtPlayerStart(const FVector& Location)
{
    const UCapsuleComponent* Capsule = Character->GetCapsuleComponent();
    const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
    const ECollisionChannel Channel = Capsule->GetCollisionObjectType();
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), HalfHeight);
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryRecoveryPlayerStart), false, Character.Get());
    const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());

    // Use the closest authored start with physically verified footing. A marker alone isn't a landing surface.
    double BestDistance = TNumericLimits<double>::Max();
    FVector BestPosition = FVector::ZeroVector;
    for (TActorIterator<APlayerStart> Start(GetWorld()); Start; ++Start)
    {
        const FVector Marker = Start->GetActorLocation();
        FHitResult Hit;
        if (!GetWorld()->SweepSingleByChannel(Hit, Marker + FVector::UpVector * (HalfHeight + 100.0f),
                Marker - FVector::UpVector * 600.0f, Capsule->GetComponentQuat(), Channel, Shape, Query, Response) ||
            Hit.bStartPenetrating || !Movement->IsWalkable(Hit))
        {
            continue;
        }
        const FVector Candidate = Hit.Location + FVector::UpVector * 2.5f;
        const double Distance = FVector::DistSquared(Location, Candidate);
        if (Distance < BestDistance && IsSafeGroundedPosition(Candidate))
        {
            BestDistance = Distance;
            BestPosition = Candidate;
        }
    }
    return BestDistance < TNumericLimits<double>::Max() && MoveToVerifiedRecoveryPosition(Location, BestPosition, true);
}

bool USanctuaryFallRecoveryComponent::MoveToVerifiedRecoveryPosition(const FVector& From, const FVector& To,
    bool bUsedPlayerStart)
{
    if (!Character->TeleportTo(To, Character->GetActorRotation()))
    {
        return false;
    }
    Character->ConsumeMovementInputVector();
    Movement->StopMovementImmediately();
    LastRecoveryFrom = From;
    LastRecoveryTo = Character->GetActorLocation();
    bLastRecoveryUsedPlayerStart = bUsedPlayerStart;
    ++RecoveryCount;
    bAwaitingMovementRelease = true;
    NeutralInputTime = 0.0f;
    UE_LOG(LogSanctuaryFallRecovery, Log, TEXT("%s recovered using %s (%s -> %s)"),
        *GetNameSafe(Character.Get()), bUsedPlayerStart ? TEXT("a verified PlayerStart") : TEXT("nearby ground"),
        *From.ToCompactString(), *LastRecoveryTo.ToCompactString());
    return true;
}

void USanctuaryFallRecoveryComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    APlayerController* Controller = Character.IsValid() ? Cast<APlayerController>(Character->GetController()) : nullptr;
    if (Controller != TickController.Get())
    {
        if (TickController.IsValid())
        {
            RemoveTickPrerequisiteActor(TickController.Get());
        }
        TickController = Controller;
        if (Controller)
        {
            AddTickPrerequisiteActor(Controller);
        }
    }
    if (!Character.IsValid() || !Movement.IsValid() || !Movement->HasValidData() || bRecoveryUnavailable ||
        !Character->IsLocallyControlled() || !Controller ||
        !Movement->GetGravityDirection().Equals(FVector::DownVector, 0.001f))
    {
        return;
    }

    if (bAwaitingMovementRelease)
    {
        const bool bHasMovement = !Character->ConsumeMovementInputVector().IsNearlyZero(0.05f);
        NeutralInputTime = bHasMovement || !Movement->IsMovingOnGround() ? 0.0f : NeutralInputTime + DeltaTime;
        if (NeutralInputTime >= ReleaseSeconds)
        {
            bAwaitingMovementRelease = false;
        }
    }

    const FVector Location = Character->GetActorLocation();
    if (Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor())
    {
        if (bHadGround && FVector::DistSquared2D(Location, LastGroundedLocation) > FMath::Square(MaximumReturnDistanceCm))
        {
            SafePositions.Reset();
            GroundedTime = 0.0f;
        }
        bHadGround = true;
        LastGroundedLocation = Location;
        GroundedTime += DeltaTime;
        FallingTime = 0.0f;
        NextFallCheck = 0.0f;
        bTriedRecoveryThisFall = false;
        NextGroundCheck -= DeltaTime;
        if (GroundedTime >= FloorSamplingInterval && NextGroundCheck <= 0.0f &&
            (SafePositions.IsEmpty() || FVector::DistSquared(Location, SafePositions.Last()) >= FMath::Square(AnchorSpacingCm)))
        {
            NextGroundCheck = FloorSamplingInterval;
            if (IsSafeGroundedPosition(Location))
            {
                if (SafePositions.Num() >= MaximumAnchors)
                {
                    SafePositions.RemoveAt(0, EAllowShrinking::No);
                }
                SafePositions.Add(Location);
            }
        }
        return;
    }

    GroundedTime = 0.0f;
    NextGroundCheck = 0.0f;
    if (!Movement->IsFalling())
    {
        // Swimming, flying and custom modes do not use ground recovery.
        FallingTime = 0.0f;
        bHadGround = false;
        SafePositions.Reset();
        return;
    }
    if (bTriedRecoveryThisFall || bAwaitingMovementRelease)
    {
        return;
    }
    if (FallingTime == 0.0f)
    {
        FallOrigin = Location;
    }
    FallingTime += DeltaTime;
    NextFallCheck -= DeltaTime;
    const float DropThreshold = FMath::Max(MinimumDropCm, 2.0f * Movement->GetMaxJumpHeightWithJumpTime());
    const double ReferenceHeight = bHadGround ? LastGroundedLocation.Z : FallOrigin.Z;
    if (FallingTime < MinimumFallingSeconds || Movement->Velocity.Z > -100.0f ||
        ReferenceHeight - Location.Z < DropThreshold || NextFallCheck > 0.0f)
    {
        return;
    }
    NextFallCheck = FallSamplingInterval;
    if (!HasSupportBelow(Location))
    {
        bTriedRecoveryThisFall = true;
        if (!RecoverToRecentGround(Location) && !RecoverAtPlayerStart(Location))
        {
            Character->ConsumeMovementInputVector();
            Movement->StopMovementImmediately();
            Movement->DisableMovement();
            bRecoveryUnavailable = true;
            UE_LOG(LogSanctuaryFallRecovery, Warning,
                TEXT("%s cannot recover: no verified ground or PlayerStart. Movement stopped; explicit reset remains available."),
                *GetNameSafe(Character.Get()));
        }
    }
}
