#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/HUD.h"
#include "Walk.h"
#include "SchoolMode.generated.h"

struct FSchoolLamp
{
    FVector Position;
    FQuat Rotation;
    float EyeZ, Width, Height, Radius;
    bool bWindow, bHall;
    class URectLightComponent* Component=nullptr;
};

// Registered components are owned by the transient actor. The controller keeps
// door/window state in the collision model independently of the visual lifetime.
struct FSchoolZone
{
    TWeakObjectPtr<class ULevelStreamingDynamic> Level;
    TWeakObjectPtr<AActor> Proxy;
    TWeakObjectPtr<AActor> Runtime;
    TWeakObjectPtr<class UStaticMeshComponent> Cover;
    float Coverage=1.f;
    void SetCoverage(float Value);
    class UInstancedStaticMeshComponent* Doors=nullptr;
    class UInstancedStaticMeshComponent* Panes=nullptr;
    class UInstancedStaticMeshComponent* Handles=nullptr;
    TMap<int32,int32> Slots;
    TArray<FSchoolLamp> Lights;
    bool bFailed=false;
};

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
    TArray<FSchoolZone> Zones;
    bool bAllDetail=false;
    int32 LoadCount=0, ReleaseCount=0, PeakZones=0;
    void UpdateZones();
    void Activate(int32 Index,bool bDetailed);
    void UpdateLeaf(int32 Index,bool bCreate);
    void TickTraversal();
    void TickStreamTest();
    int32 TestPhase=-1, TestFrames=0;
    TWeakObjectPtr<class ULevelStreamingDynamic> OldLevel;
    UPROPERTY()
    TObjectPtr<class UStaticMesh> UnitCube;
    UPROPERTY()
    TObjectPtr<class UMaterialInterface> Glass;
    UPROPERTY()
    TObjectPtr<class UMaterialInterface> Door;
    UPROPERTY()
    TObjectPtr<class UMaterialInterface> Knob;
    void PlaceView(int32 Site);
    int32 DormSite = 0;
    FVector LastLightEye = FVector(0, 0, -10000);
    FVector LastStreetEye = FVector(0, 0, -10000);
    TArray<FVector> StreetHeads;
    UPROPERTY(Transient)
    TArray<TObjectPtr<class USpotLightComponent>> StreetPool;
    bool bStreetLights = true;
    void RefreshStreetLights(const FVector& Eye);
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
