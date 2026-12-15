#pragma once

#include "Components/ActorComponent.h"
#include "SanctuaryFallRecoveryComponent.generated.h"

class ACharacter;
class APlayerController;
class UCharacterMovementComponent;

/** Opt-in, local-player recovery for this trial's upright walking pawn. */
UCLASS(ClassGroup = (Sanctuary), meta = (BlueprintSpawnableComponent))
class SANCTUARYFALLRECOVERY_API USanctuaryFallRecoveryComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    USanctuaryFallRecoveryComponent();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Transient, Category = "Fall Recovery")
    int32 RecoveryCount = 0;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Transient, Category = "Fall Recovery")
    FVector LastRecoveryFrom = FVector::ZeroVector;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Transient, Category = "Fall Recovery")
    FVector LastRecoveryTo = FVector::ZeroVector;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Transient, Category = "Fall Recovery")
    bool bAwaitingMovementRelease = false;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Transient, Category = "Fall Recovery")
    bool bLastRecoveryUsedPlayerStart = false;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Transient, Category = "Fall Recovery")
    bool bRecoveryUnavailable = false;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
    bool IsSafeGroundedPosition(const FVector& Location) const;
    bool HasSupportBelow(const FVector& Location) const;
    bool RecoverToRecentGround(const FVector& Location);
    bool RecoverAtPlayerStart(const FVector& Location);
    bool MoveToVerifiedRecoveryPosition(const FVector& From, const FVector& To, bool bUsedPlayerStart);

    TWeakObjectPtr<ACharacter> Character;
    TWeakObjectPtr<APlayerController> TickController;
    TWeakObjectPtr<UCharacterMovementComponent> Movement;
    TArray<FVector, TInlineAllocator<8>> SafePositions;
    FVector LastGroundedLocation = FVector::ZeroVector;
    FVector FallOrigin = FVector::ZeroVector;
    float GroundedTime = 0.0f;
    float FallingTime = 0.0f;
    float NeutralInputTime = 0.0f;
    float NextGroundCheck = 0.0f;
    float NextFallCheck = 0.0f;
    bool bHadGround = false;
    bool bTriedRecoveryThisFall = false;
};
