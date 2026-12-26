#include "JiadingMode.h"
#include "Engine/Canvas.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"

namespace
{
    const FLinearColor Panel(.007f,.019f,.029f,.93f);
    const FLinearColor Accent(1.f,.56f,.10f);
    const FLinearColor Light(.74f,.86f,.88f);
}

void AJiadingHUD::BeginPlay()
{
    Super::BeginPlay();
    const FString Directory=FPaths::ProjectContentDir()/TEXT("Generated");
    LocalMap=FImageUtils::ImportFileAsTexture2D(Directory/TEXT("jiading-map.png"));
    Overview=FImageUtils::ImportFileAsTexture2D(Directory/TEXT("jiading-overview.png"));
    if (!LocalMap || !Overview)
        UE_LOG(LogTemp,Warning,TEXT("Jiading minimap missing. Rebuild the Jiading whitebox."));
}

void AJiadingHUD::DrawMap(const FVector2D& XY,double Yaw,bool bOverview,bool bFlying)
{
    UTexture2D* Map=bOverview ? Overview.Get() : LocalMap.Get();
    if (!Map) return;
    const float Width=FMath::Clamp(FMath::Min(Canvas->SizeY*.27f,Canvas->SizeX*.22f),124.f,300.f);
    const float Height=bOverview ? Width*1.2f : Width;
    const float Left=Canvas->SizeX-Width-26, Top=50;
    const float Span=bOverview ? 2000.f : (bFlying ? 640.f : 360.f);
    const float Scale=Width/Span;
    const double X0=FMath::Clamp(XY.X-Span/2.,-1000.,1000.-Span);
    const double Y1=bOverview ? 1200. : FMath::Clamp(XY.Y+Span/2.,-1200.+Span,1200.);
    const FVector2D Marker(Left+(XY.X-X0)*Scale, Top+(Y1-XY.Y)*Scale);

    DrawRect(Panel,Left-7,Top-30,Width+14,Height+60);
    DrawTexture(Map,Left,Top,Width,Height,(X0+1000)/2000,(1200-Y1)/2400,
                Span/2000, bOverview ? 1.f : Span/2400);
    const int Heading=FMath::RoundToInt(FRotator::ClampAxis(Yaw))%360;
    DrawText(bOverview ? TEXT("CAMPUS") : TEXT("LOCAL"),Light,Left+3,Top-23);
    DrawText(FString::Printf(TEXT("%03d deg"),Heading),Accent,Left+Width-61,Top-23);
    DrawText(TEXT("+Y"),Light,Left+3,Top+Height+7);
    DrawLine(Left+26,Top+Height+19,Left+26,Top+Height+8,Light,1.5f);
    DrawLine(Left+22,Top+Height+12,Left+26,Top+Height+8,Light,1.5f);
    DrawLine(Left+30,Top+Height+12,Left+26,Top+Height+8,Light,1.5f);
    const int Metres=bOverview ? 500 : (bFlying ? 100 : 50);
    const float Right=Left+Width-4, Base=Top+Height+15;
    DrawLine(Right-Metres*Scale,Base,Right,Base,Light,2);
    DrawLine(Right,Base-4,Right,Base+1,Light,2);
    DrawLine(Right-Metres*Scale,Base-4,Right-Metres*Scale,Base+1,Light,2);
    DrawText(FString::Printf(TEXT("%d m"),Metres),Light,Right-Metres*Scale-43,Base-8);

    // Fixed +Y up. UE yaw runs clockwise from map +Y toward map +X.
    const FVector2D Forward=FVector2D(0,-1).GetRotated(Yaw);
    const FVector2D Side(-Forward.Y,Forward.X);
    TArray<FCanvasUVTri> Triangles;
    auto Arrow=[&](double Radius,FLinearColor Color)
    {
        for (double Sign : {-1.,1.})
        {
            FCanvasUVTri Tri{};
            Tri.V0_Pos=Marker+Forward*Radius;
            Tri.V1_Pos=Marker+(Side*(Sign*.67)-Forward*.72)*Radius;
            Tri.V2_Pos=Marker-Forward*(Radius*.38);
            Tri.V0_Color=Tri.V1_Color=Tri.V2_Color=Color;
            Triangles.Add(Tri);
        }
    };
    Arrow(15.,FLinearColor(.004f,.01f,.018f));
    Arrow(12.,FLinearColor::White);
    Arrow(9.,FLinearColor(1.f,.22f,.01f));
    Canvas->K2_DrawTriangle(nullptr,MoveTemp(Triangles));
}

void AJiadingHUD::DrawHUD()
{
    Super::DrawHUD();
    const auto* Walker=PlayerOwner ? Cast<AJiadingWalker>(PlayerOwner->GetPawn()) : nullptr;
    if (!Canvas || !Walker || FParse::Param(FCommandLine::Get(),TEXT("JiadingBench"))) return;
    const FVector P=Walker->GetActorLocation()*.01;
    DrawMap(FVector2D(P.Y,P.X),Walker->Heading(),Walker->IsOverview(),Walker->InFlight());
    const TCHAR* Mode=Walker->IsPlanView()?TEXT("PLAN"):(Walker->InFlight()?TEXT("FLY"):TEXT("WALK"));
    const FString Location=FString::Printf(TEXT("%s    X  %.1f    Y  %.1f    Z  %.1f m"),Mode,P.Y,P.X,P.Z);
    const FString Keys=Walker->InFlight()
        ? TEXT("F  Land    T  Plan    E / Q  Up / Down    Shift  Fast    M  Map    H  Hide")
        : TEXT("F  Fly    M  Map    1 / 2 / 3  Sites    R  Reset    H  Hide");
    float W1,H1,W2,H2;
    GetTextSize(Location,W1,H1,nullptr,1.16f);
    GetTextSize(Keys,W2,H2,nullptr,1.f);
    const float Y=Canvas->SizeY-81.f;
    DrawRect(Panel,20,Y,FMath::Max(W1,W2)+32,61);
    DrawRect(Accent,20,Y,3,61);
    DrawText(Location,FLinearColor::White,35,Y+9,nullptr,1.16f);
    DrawText(Keys,Light,35,Y+34);
}
