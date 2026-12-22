#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/HUD.h"
#include "Walk.h"
#include "SchoolMode.generated.h"

UCLASS()
class ASCHOOL_API ASchoolDaylight : public AActor
{
    GENERATED_BODY()
public:
    ASchoolDaylight();
};

UCLASS()
class ASCHOOL_API ASchoolHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

UCLASS()
class ASCHOOL_API ASchoolMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ASchoolMode();
};

UCLASS()
class ASCHOOL_API ASchoolWalker : public APawn
{
    GENERATED_BODY()
public:
    ASchoolWalker();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaTime) override;
    const campus::World& Scene() const { return Model; }
    bool ShowHelp() const { return bHelp; }
    int32 FrameLimit() const { return MaxFPS; }

private:
    campus::World Model;
    bool bLoaded = false;
    bool bHelp = true;
    UPROPERTY()
    TObjectPtr<class UCameraComponent> Eyes;
    UPROPERTY()
    TMap<int32,TObjectPtr<class UStaticMeshComponent>> Moving;
    UPROPERTY()
    TArray<TObjectPtr<class URectLightComponent>> Lamps;
    FVector LastLightEye = FVector(0, 0, -10000);
    int32 MaxFPS = 60;
    int32 PreviewFrame = -1;
    bool bBenchmark = false;
    double LastSample = 0;
    TArray<double> FrameTimes;
    void TickBenchmark();
    void TickPreview();
    void RefreshLights();
    void BuildScene();
    void UpdateEyes();
};
