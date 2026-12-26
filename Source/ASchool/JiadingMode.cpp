#include "JiadingMode.h"
#include "Walk.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
    FIntPoint CellAt(FVector2D P)
    {
        return FIntPoint(FMath::FloorToInt(P.X/24), FMath::FloorToInt(P.Y/24));
    }
}

AJiadingMode::AJiadingMode()
{
    DefaultPawnClass = AJiadingWalker::StaticClass();
    HUDClass = AJiadingHUD::StaticClass();
}

AJiadingWalker::AJiadingWalker()
{
    PrimaryActorTick.bCanEverTick = true;
    auto* Eyes = CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
    SetRootComponent(Eyes);
    Eyes->FieldOfView = 87;
    bUseControllerRotationYaw = false;
}

void AJiadingWalker::BeginPlay()
{
    Super::BeginPlay();
    FString Text;
    FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir()/TEXT("Generated/jiading.scene")));
    std::istringstream In(TCHAR_TO_UTF8(*Text));
    std::string Header;
    int Count = 0;
    In >> Header >> Count;
    if (Header == "JIADING1" && Count >= 1 && Count <= 4)
    {
        for (int i=0; i<Count; ++i)
        {
            FVector P;
            if (In >> P.X >> P.Y >> P.Z) Starts.Add(P);
        }
        FWall Wall;
        while (In >> Wall.A.X >> Wall.A.Y >> Wall.B.X >> Wall.B.Y)
        {
            Boundaries.Add(Wall);
            const FIntPoint Lo=CellAt(Wall.A.ComponentMin(Wall.B)-FVector2D(1,1));
            const FIntPoint Hi=CellAt(Wall.A.ComponentMax(Wall.B)+FVector2D(1,1));
            for (int x=Lo.X; x<=Hi.X; ++x)
                for (int y=Lo.Y; y<=Hi.Y; ++y)
                    Cells.FindOrAdd(FIntPoint(x,y)).Add(Wall);
        }
    }
    if (Starts.IsEmpty() || Cells.IsEmpty())
    {
        UE_LOG(LogTemp, Error, TEXT("Missing Jiading collision or start positions. Rebuild Jiading."));
        Starts.Reset();
        return;
    }
    ResetAt(0);
    const bool Test=FParse::Param(FCommandLine::Get(),TEXT("JiadingBench"));
    if (Test) Sample=0;
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("JiadingFlightTest"))) FlightFrame=0;
#endif
    if (GetWorld()->WorldType==EWorldType::Game) GEngine->SetMaxFPS(Test ? 0 : 60);
    UE_LOG(LogTemp, Display, TEXT("JiadingWalk ready: %d cells, %d starts"),Cells.Num(),Starts.Num());
}

void AJiadingWalker::ResetAt(int32 Index)
{
    if (!Starts.IsValidIndex(Index)) return;
    const FVector P=Starts[Index];
    Position=FVector2D(P.X,P.Y);
    bFlying=bPlan=false;
    Altitude=EyeHeight;
    View=FRotator(Index>=2 ? -10 : -3,P.Z,0);
    ApplyView();
}

void AJiadingWalker::ApplyView()
{
    SetActorLocationAndRotation(FVector(Position.Y,Position.X,Altitude)*100,
                                bPlan ? FRotator(-90,0,0) : View);
}

bool AJiadingWalker::CanLand(FVector2D Point) const
{
    // The exported rings enclose the entire walkable set, including bridge
    // corridors and islands. Count crossings once per edge, not once per cell.
    bool Inside=false;
    for (const FWall& Wall : Boundaries)
    {
        const auto& A=Wall.A;
        const auto& B=Wall.B;
        if ((A.Y>Point.Y)!=(B.Y>Point.Y) &&
            Point.X < A.X+(Point.Y-A.Y)*(B.X-A.X)/(B.Y-A.Y))
            Inside=!Inside;
    }
    if (!Inside) return false;
    if (const auto* Walls=Cells.Find(CellAt(Point)))
        for (const FWall& Wall : *Walls)
            if ((Point-FMath::ClosestPointOnSegment2D(Point,Wall.A,Wall.B)).SizeSquared()<.32*.32) return false;
    return true;
}

FVector2D AJiadingWalker::LandingPoint() const
{
    if (CanLand(Position)) return Position;
    FVector2D Near=Position;
    double Best=TNumericLimits<double>::Max();
    for (const FWall& Wall : Boundaries)
    {
        const FVector2D P=FMath::ClosestPointOnSegment2D(Position,Wall.A,Wall.B);
        const double D=(P-Position).SizeSquared();
        if (D<Best){Best=D; Near=P;}
    }
    const FVector2D Out=(Near-Position).GetSafeNormal();
    for (double Radius : {.65,1.5,4.,10.})
        for (int i=0; i<16; ++i)
        {
            const FVector2D Dir=Out.IsNearlyZero() ? FVector2D(1,0) : Out;
            const FVector2D P=Near+Dir.GetRotated(i*22.5)*Radius;
            if (CanLand(P)) return P;
        }
    return Takeoff;
}

void AJiadingWalker::ToggleFlight()
{
    if (!bFlying) Takeoff=Position;
    else
    {
        Position=LandingPoint();
        Altitude=EyeHeight;
        bPlan=false;
        View.Pitch=FMath::Clamp(View.Pitch,-30.,30.);
    }
    bFlying=!bFlying;
}

void AJiadingWalker::Fly(FVector2D Axes,double Climb,double Distance)
{
    const FVector Forward=bPlan ? FVector::ForwardVector : View.Vector();
    const FVector Right=FRotator(0,Heading(),0).RotateVector(FVector::RightVector);
    const FVector Delta=(Forward*Axes.Y+Right*Axes.X+FVector::UpVector*Climb).GetSafeNormal()*Distance;
    Position.X=FMath::Clamp(Position.X+Delta.Y,-1000.,1000.);
    Position.Y=FMath::Clamp(Position.Y+Delta.X,-1200.,1200.);
    Altitude=FMath::Clamp(Altitude+Delta.Z,EyeHeight,1500.);
}

void AJiadingWalker::MoveStep(FVector2D Delta)
{
    FVector2D Next=Position+Delta;
    if (const auto* Walls=Cells.Find(CellAt(Next)))
    {
        for (int Pass=0; Pass<3; ++Pass)
        {
            bool Hit=false;
            for (const FWall& Wall : *Walls)
            {
                const FVector2D D=Wall.B-Wall.A;
                double T=FMath::Clamp(((Next-Wall.A)|D)/FMath::Max(D.SizeSquared(),1.e-10),0.,1.);
                const FVector2D N=Next-(Wall.A+T*D);
                const double L=N.SizeSquared();
                if (L<.32*.32)
                {
                    if (L<1.e-12) return;
                    Next+=N*(.321/FMath::Sqrt(L)-1);
                    Hit=true;
                }
            }
            if (!Hit) break;
        }
    }
    Position=Next;
}

void AJiadingWalker::Benchmark()
{
    const int Local=Sample%240;
    const int Site=Sample/240;
    if (!Local) ResetAt(Site);
    const double Now=FPlatformTime::Seconds();
    if (Local>=80) Samples.Add((Now-LastTime)*1000.);
    LastTime=Now;
    View.Yaw+=.16;
    if (Local>=80) MoveStep(FVector2D(0,.018).GetRotated(-View.Yaw));
    if (Local==40)
        FScreenshotRequest::RequestScreenshot(FPaths::ProjectDir()/FString::Printf(TEXT("Preview/Jiading%d.png"),Site),false,false);
    if (Local==239)
    {
        Samples.Sort();
        double Sum=0;
        for (double Ms : Samples) Sum+=Ms;
        UE_LOG(LogTemp,Display,TEXT("JiadingBench site %d: %.1f fps, p95 %.2f ms"),Site,1000.*Samples.Num()/Sum,Samples[Samples.Num()*95/100]);
        Samples.Reset();
        if (Site+1==Starts.Num()) FPlatformMisc::RequestExit(false);
    }
    ++Sample;
}

void AJiadingWalker::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    auto* PC=Cast<APlayerController>(GetController());
    if (!PC || Starts.IsEmpty()) return;
    if (Sample>=0) Benchmark();
    else
    {
        if (PC->WasInputKeyJustPressed(EKeys::Escape) && GetWorld()->WorldType==EWorldType::Game)
            FPlatformMisc::RequestExit(false);
        if (PC->WasInputKeyJustPressed(EKeys::R)) ResetAt(0);
        if (PC->WasInputKeyJustPressed(EKeys::H) && PC->GetHUD()) PC->GetHUD()->ShowHUD();
        if (PC->WasInputKeyJustPressed(EKeys::One)) ResetAt(1);
        if (PC->WasInputKeyJustPressed(EKeys::Two)) ResetAt(2);
        if (PC->WasInputKeyJustPressed(EKeys::Three)) ResetAt(3);
        if (PC->WasInputKeyJustPressed(EKeys::F)) ToggleFlight();
        if (PC->WasInputKeyJustPressed(EKeys::M)) bOverview=!bOverview;
        if (bFlying && PC->WasInputKeyJustPressed(EKeys::T)) bPlan=!bPlan;
        if (PC->PlayerInput && !bPlan)
        {
            const double Sens=FMath::RadiansToDegrees(campus::lookSensitivity);
            View.Yaw=FRotator::NormalizeAxis(View.Yaw+Sens*PC->PlayerInput->GetRawKeyValue(EKeys::MouseX));
            const double Limit=bFlying ? 89.5 : 82.;
            View.Pitch=FMath::Clamp(View.Pitch+Sens*PC->PlayerInput->GetRawKeyValue(EKeys::MouseY),-Limit,Limit);
        }
        const FVector2D Axes(PC->IsInputKeyDown(EKeys::D)-PC->IsInputKeyDown(EKeys::A),
                             PC->IsInputKeyDown(EKeys::W)-PC->IsInputKeyDown(EKeys::S));
        const float DT=FMath::Min(DeltaSeconds,.08f);
        const bool Fast=PC->IsInputKeyDown(EKeys::LeftShift);
        if (bFlying)
        {
            const bool Up=PC->IsInputKeyDown(EKeys::E)||PC->IsInputKeyDown(EKeys::SpaceBar);
            const bool Down=PC->IsInputKeyDown(EKeys::Q)||PC->IsInputKeyDown(EKeys::LeftControl);
            Fly(Axes,Up-Down,DT*(Fast?100.:22.));
        }
        else if (!Axes.IsNearlyZero())
        {
            const FVector2D Direction=Axes.GetSafeNormal().GetRotated(-View.Yaw);
            const float Distance=DT*(Fast?8.f:2.7f);
            const int Steps=FMath::Max(1,FMath::CeilToInt(Distance/.14f));
            for (int i=0; i<Steps; ++i) MoveStep(Direction*(Distance/Steps));
        }
    }
    ApplyView();
#if !UE_BUILD_SHIPPING
    if (FlightFrame>=0) CheckFlight(PC);
#endif
}

#if !UE_BUILD_SHIPPING
// Offscreen smoke test against the saved campus, using the normal input path.
void AJiadingWalker::CheckFlight(APlayerController* PC)
{
    auto Key=[PC](FKey K,bool Press=true)
    {
        PC->InputKey(FInputKeyEventArgs(nullptr,INPUTDEVICEID_NONE,K,Press?IE_Pressed:IE_Released,
                    Press?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    auto Capture=[](const TCHAR* Name)
    {
        FScreenshotRequest::RequestScreenshot(FPaths::ProjectDir()/TEXT("Preview")/Name,false,false);
    };
    switch (FlightFrame++)
    {
        case 20: Key(EKeys::Two); break;
        case 21: Key(EKeys::Two,false); break;
        case 30: Capture(TEXT("JiadingWalkHUD.png")); break;
        case 34: Key(EKeys::F); Key(EKeys::E); Key(EKeys::LeftShift); break;
        case 35: Key(EKeys::F,false); break;
        case 55:
            if (!bFlying || Altitude<10) UE_LOG(LogTemp,Error,TEXT("FlightCheck: takeoff failed"));
            Key(EKeys::E,false); Key(EKeys::LeftShift,false);
            Altitude=180; View=FRotator(-32,42,0);
            Key(EKeys::M); break;
        case 56: Key(EKeys::M,false); break;
        case 72: Capture(TEXT("JiadingFlight.png")); break;
        case 77: Key(EKeys::T); Key(EKeys::M); Key(EKeys::W); break;
        case 78: Key(EKeys::T,false); Key(EKeys::M,false); break;
        case 94:
            if (!bPlan || bOverview || Position.Y<=Takeoff.Y) UE_LOG(LogTemp,Error,TEXT("FlightCheck: plan movement failed"));
            Key(EKeys::W,false); Capture(TEXT("JiadingPlan.png")); break;
        case 100: Position=Takeoff; Key(EKeys::F); break;
        case 101: Key(EKeys::F,false); break;
        case 105:
            if (bFlying || bPlan || Altitude!=EyeHeight || Position!=Takeoff || !CanLand(Position))
                UE_LOG(LogTemp,Error,TEXT("FlightCheck: bridge landing failed"));
            for (const FVector2D P : {FVector2D(-239,-43),FVector2D(-270,-185),FVector2D(-1000,1200)})
            {
                Position=P;
                const FVector2D Safe=LandingPoint();
                if (!CanLand(Safe) || Safe==Takeoff) UE_LOG(LogTemp,Error,TEXT("FlightCheck: unsafe landing"));
                UE_LOG(LogTemp,Display,TEXT("FlightCheck: %.1f %.1f -> %.1f %.1f"),P.X,P.Y,Safe.X,Safe.Y);
            }
            UE_LOG(LogTemp,Display,TEXT("FlightCheck: complete"));
            FPlatformMisc::RequestExit(false);
            break;
    }
}
#endif
