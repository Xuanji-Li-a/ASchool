#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "DormMode.generated.h"

// One saved component per material. The same instance transforms drive Chaos and rendering.
UCLASS()
class ASCHOOL_API ADormBatch : public AActor
{
    GENERATED_BODY()
public:
    ADormBatch();
    // Empty on structural batches. Targets keep the opening selectable after sliding.
    UPROPERTY(EditAnywhere, Category="Dorm")
    TArray<int32> Controls;
    UPROPERTY(EditAnywhere, Category="Dorm")
    TArray<float> Travel;
    UPROPERTY(EditAnywhere, Category="Dorm")
    FString Kind;
};

UCLASS()
class ASCHOOL_API ADormMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ADormMode();
};

UCLASS()
class ASCHOOL_API ADormHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

UCLASS()
class ASCHOOL_API ADormWalker : public ACharacter
{
    GENERATED_BODY()
public:
    ADormWalker();
    virtual void BeginPlay() override;
    virtual void Tick(float Seconds) override;
    bool Flying() const { return bInspect; }
    const TCHAR* QualityLabel() const;
    FString Hint() const;
private:
    struct FPiece
    {
        TWeakObjectPtr<class UInstancedStaticMeshComponent> Mesh;
        int32 Index;
        FTransform Closed;
        float Distance;
    };
    struct FSlide
    {
        TArray<FPiece> Parts;
        FTransform Opening;
        FString Kind;
        float Progress=0;
        bool bOpening=false;
    };
    TMap<int32,FSlide> Slides;
    TArray<int32> Moving;
    int32 Focus=INDEX_NONE;
    void ReadSlides();
    bool Occupied(const FSlide& Slide) const;
    int32 LookAtSlide() const;
    bool UseSlide(int32 Id);
    void UpdateSlides(float Seconds);
    void ReadCeilingLights();
    void ApplyQuality(int32 Preset);
    int32 Quality=1;
    void RefreshLights();
    TArray<FVector> CeilingLights;
    UPROPERTY(Transient)
    TArray<TObjectPtr<class USpotLightComponent>> LocalLights;
    FVector PreviousLightEye=FVector(0,0,-1.e8);
    bool bUseLights=true;
    FVector Start, LastWalk;
    FRotator View, StartView;
    bool bInspect=false;
    void ToggleFlight();
    void ResetWalk(FVector Location);
#if !UE_BUILD_SHIPPING
    struct FTarget { FVector Feet; double Yaw; FString Label; };
    TArray<FTarget> Route;
    TArray<double> Timings;
    int32 Target=0, Hold=0;
    int32 Testing=INDEX_NONE;
    int32 LastUsed=INDEX_NONE;
    double Elapsed=0, LastFrame=0;
    void FollowRoute(float Seconds);
#endif
};
