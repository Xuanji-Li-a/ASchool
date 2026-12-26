#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/HUD.h"
#include "JiadingMode.generated.h"

UCLASS()
class ASCHOOL_API AJiadingHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void BeginPlay() override;
    virtual void DrawHUD() override;
private:
    UPROPERTY(Transient)
    TObjectPtr<class UTexture2D> LocalMap;
    UPROPERTY(Transient)
    TObjectPtr<class UTexture2D> Overview;
    void DrawMap(const FVector2D& XY,double Yaw,bool bOverview,bool bFlying);
};

UCLASS()
class ASCHOOL_API AJiadingMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    AJiadingMode();
};

// Position and altitude are in layout metres, not UE centimetres.
UCLASS()
class ASCHOOL_API AJiadingWalker : public APawn
{
    GENERATED_BODY()
public:
    AJiadingWalker();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    bool InFlight() const { return bFlying; }
    bool IsPlanView() const { return bPlan; }
    bool IsOverview() const { return bOverview; }
    double Heading() const { return bPlan ? 0. : View.Yaw; }

private:
    struct FWall { FVector2D A, B; };
    TMap<FIntPoint,TArray<FWall>> Cells;
    TArray<FWall> Boundaries;
    TArray<FVector> Starts;
    FVector2D Position;
    FVector2D Takeoff;
    static constexpr double EyeHeight=1.68;
    double Altitude=EyeHeight;
    bool bFlying=false, bPlan=false, bOverview=false;
    FRotator View;
    int32 Sample = -1;
    double LastTime = 0;
    TArray<double> Samples;
    void ResetAt(int32 Index);
    void ToggleFlight();
    void Fly(FVector2D Axes,double Climb,double Distance);
    bool CanLand(FVector2D Point) const;
    FVector2D LandingPoint() const;
    void ApplyView();
    void MoveStep(FVector2D Delta);
    void Benchmark();
#if !UE_BUILD_SHIPPING
    int32 FlightFrame=-1;
    void CheckFlight(APlayerController* PC);
#endif
};
