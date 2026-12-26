#include "DormMode.h"
#include "Walk.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

ADormBatch::ADormBatch()
{
    auto* Batch=CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Pieces"));
    SetRootComponent(Batch);
    Batch->SetMobility(EComponentMobility::Static);
    Batch->SetCollisionProfileName(TEXT("BlockAll"));
    Batch->SetGenerateOverlapEvents(false);
    Batch->SetCanEverAffectNavigation(false);
}

ADormMode::ADormMode()
{
    DefaultPawnClass=ADormWalker::StaticClass();
    HUDClass=ADormHUD::StaticClass();
}

void ADormHUD::DrawHUD()
{
    Super::DrawHUD();
    const auto* Walker=Cast<ADormWalker>(GetOwningPawn());
    if (!Walker) return;
    static const bool bTest=FParse::Param(FCommandLine::Get(),TEXT("DormCheck"));
    if (bTest) return;
    DrawRect(FLinearColor(.012,.032,.045,.78),16,16,595,34);
    DrawText(Walker->Flying() ? TEXT("Y19   /   FLY      WASD   E/Q Up/Down     F Land     R Reset     H HUD")
                             : TEXT("Y19   /   WALK    WASD   Shift Run     E Use     F Fly     R Reset     H HUD"),
             FLinearColor::White,28,24,nullptr,1.1f);
    DrawRect(FLinearColor(.012,.032,.045,.78),16,50,195,29);
    DrawText(FString::Printf(TEXT("F7 Lights   F8 %s"),Walker->QualityLabel()),
             FLinearColor::White,28,58,nullptr,1.0f);
    if (!Walker->Flying())
    {
        const float X=Canvas->SizeX*.5f, Y=Canvas->SizeY*.5f;
        const FString Action=Walker->Hint();
        DrawRect(FLinearColor::Black,X-3,Y-3,6,6);
        DrawRect(FLinearColor::White,X-2,Y-2,4,4);
        if (!Action.IsEmpty())
        {
            DrawRect(FLinearColor(.01,.045,.05,.88),X-97,Y+21,194,33);
            DrawText(Action,FLinearColor::White,X-83,Y+29,nullptr,1.1f);
        }
    }
}

ADormWalker::ADormWalker()
{
    PrimaryActorTick.bCanEverTick=true;
    GetCapsuleComponent()->InitCapsuleSize(29,90);
    auto* Eyes=CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
    Eyes->SetupAttachment(GetRootComponent());
    Eyes->SetRelativeLocation(FVector(0,0,76));
    Eyes->bUsePawnControlRotation=true;
    Eyes->FieldOfView=87;
    Eyes->PostProcessSettings.bOverride_AmbientOcclusionRadius=true;
    Eyes->PostProcessSettings.AmbientOcclusionRadius=54.f;
    bUseControllerRotationYaw=false;
    auto* Move=GetCharacterMovement();
    Move->MaxStepHeight=28;
    Move->MaxWalkSpeed=265;
    Move->BrakingDecelerationWalking=3600;
    Move->bCanWalkOffLedges=true;
}

void ADormWalker::BeginPlay()
{
    Super::BeginPlay();
    ReadSlides();
    ReadCeilingLights();
    ApplyQuality(1);
    Start=GetActorLocation();
    StartView=GetActorRotation();
    StartView.Pitch=11;
    View=StartView;
    if (GetWorld()->WorldType==EWorldType::Game) GEngine->SetMaxFPS(60);
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("DormCheck")))
    {
        GEngine->SetMaxFPS(0);
        FString Text;
        FFileHelper::LoadFileToString(Text,*(FPaths::ProjectDir()/TEXT("Build/Y19/route.txt")));
        std::istringstream In(TCHAR_TO_UTF8(*Text));
        std::string Label;
        FTarget P;
        while (In>>P.Feet.X>>P.Feet.Y>>P.Feet.Z>>P.Yaw>>Label)
        {
            P.Label=UTF8_TO_TCHAR(Label.c_str());
            Route.Add(P);
        }
        UE_LOG(LogTemp,Display,TEXT("Y19 route %d points, spawn %s"),Route.Num(),*Start.ToString());
        if (Route.IsEmpty()) FPlatformMisc::RequestExit(false);
    }
#endif
}

void ADormWalker::ResetWalk(FVector Location)
{
    SetActorLocation(Location,false,nullptr,ETeleportType::TeleportPhysics);
    SetActorEnableCollision(true);
    GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    GetCharacterMovement()->StopMovementImmediately();
    bInspect=false;
}

void ADormWalker::ToggleFlight()
{
    if (!bInspect)
    {
        LastWalk=GetActorLocation();
        GetCharacterMovement()->StopMovementImmediately();
        GetCharacterMovement()->DisableMovement();
        SetActorEnableCollision(false);
        bInspect=true;
        return;
    }
    // Sweep a full capsule so a low ceiling or a wall cannot trap the player.
    FHitResult Hit;
    const FVector Here=GetActorLocation();
    const auto Shape=GetCapsuleComponent()->GetCollisionShape();
    const bool Clear=GetWorld()->SweepSingleByChannel(Hit,Here,Here-FVector(0,0,50000),
        FQuat::Identity,ECC_Pawn,Shape,FCollisionQueryParams(SCENE_QUERY_STAT(DormLand),false,this));
    ResetWalk(Clear && !Hit.bStartPenetrating && Hit.ImpactNormal.Z>.75 ?
        Hit.Location+FVector(0,0,2) : LastWalk);
}

void ADormWalker::Tick(float Seconds)
{
    Super::Tick(Seconds);
    auto* PC=Cast<APlayerController>(GetController());
    if (!PC) return;
    UpdateSlides(Seconds);
    if (PC->WasInputKeyJustPressed(EKeys::F8)) ApplyQuality((Quality+1)%3);
    if (PC->WasInputKeyJustPressed(EKeys::F7))
    {
        bUseLights=!bUseLights;
        PreviousLightEye.Z=-1.e8;
    }
    RefreshLights();
    if (PC->WasInputKeyJustPressed(EKeys::Escape) && GetWorld()->WorldType==EWorldType::Game)
        FPlatformMisc::RequestExit(false);
#if !UE_BUILD_SHIPPING
    if (!Route.IsEmpty())
    {
        FollowRoute(Seconds);
        PC->SetControlRotation(View);
        return;
    }
#endif
    if (PC->WasInputKeyJustPressed(EKeys::H) && PC->GetHUD()) PC->GetHUD()->ShowHUD();
    if (PC->WasInputKeyJustPressed(EKeys::R)) { ResetWalk(Start); View=StartView; }
    if (PC->WasInputKeyJustPressed(EKeys::F) && (bInspect || GetCharacterMovement()->IsMovingOnGround()))
        ToggleFlight();
    if (PC->PlayerInput)
    {
        const double Scale=FMath::RadiansToDegrees(campus::lookSensitivity);
        View.Yaw=FRotator::NormalizeAxis(View.Yaw+Scale*PC->PlayerInput->GetRawKeyValue(EKeys::MouseX));
        View.Pitch=FMath::Clamp(View.Pitch+Scale*PC->PlayerInput->GetRawKeyValue(EKeys::MouseY),-88.,88.);
    }
    PC->SetControlRotation(View);
    Focus=bInspect ? INDEX_NONE : LookAtSlide();
    if (!bInspect && (PC->WasInputKeyJustPressed(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::LeftMouseButton)))
        UseSlide(Focus);
    const bool Fast=PC->IsInputKeyDown(EKeys::LeftShift);
    const double X=PC->IsInputKeyDown(EKeys::W)-PC->IsInputKeyDown(EKeys::S);
    const double Y=PC->IsInputKeyDown(EKeys::D)-PC->IsInputKeyDown(EKeys::A);
    const double Z=PC->IsInputKeyDown(EKeys::E)-PC->IsInputKeyDown(EKeys::Q);
    if (bInspect)
    {
        const FVector Dir=View.RotateVector(FVector(X,Y,0))+FVector(0,0,Z);
        AddActorWorldOffset(Dir.GetSafeNormal()*(Fast?2200.:600.)*FMath::Min(.08f,Seconds));
    }
    else
    {
        GetCharacterMovement()->MaxWalkSpeed=Fast?485:265;
        AddMovementInput(FRotator(0,View.Yaw,0).RotateVector(FVector(X,Y,0)).GetSafeNormal());
    }
}

#if !UE_BUILD_SHIPPING
// Drive real character movement through entry, rooms and both towers, without teleporting.
void ADormWalker::FollowRoute(float Seconds)
{
    if (!Route.IsValidIndex(Target)) return;
#if WITH_EDITOR
    // Let async shader jobs retire before sampling a cold-start exterior.
    if (Target==0 && Hold==0 && (GetWorld()->GetTimeSeconds()<1.5f ||
        FAssetCompilingManager::Get().GetNumRemainingAssets()>0)) return;
#endif
    auto* Move=GetCharacterMovement();
    const auto& P=Route[Target];
    // Optional repeatable subpixel motion for comparing facade filtering in game frames.
    static const bool bSweep=FParse::Param(FCommandLine::Get(),TEXT("DormFacadeSweep"));
    if (bSweep)
    {
        if (!bInspect) ToggleFlight();
        View=FRotator(0,P.Yaw,0);
        const int32 Frame=Hold++-40;
        const bool bClose=Frame>=24;
        const FVector Offset=bClose ? FVector(3400,650,-4) : FVector(0,0,804+1.6*Frame);
        SetActorLocation(P.Feet+View.RotateVector(Offset));
        if ((Frame>=0 && !bClose) || Frame==64)
        {
            const FString Name=bClose ? TEXT("Near.png") : FString::Printf(TEXT("Rise%02d.png"),Frame);
            FScreenshotRequest::RequestScreenshot(FPaths::ProjectDir()/TEXT("Preview/Y19/Sweep")/Name,false,false);
        }
        if (Frame>65) FPlatformMisc::RequestExit(false);
        return;
    }
    const FVector Delta=P.Feet+FVector(0,0,92)-GetActorLocation();
    const double Dist=Delta.Size2D();
    Elapsed+=Seconds;
    if (Elapsed>25)
    {
        UE_LOG(LogTemp,Error,TEXT("Y19 blocked at %d %s delta %s"),Target,*GetActorLocation().ToString(),*Delta.ToString());
        FPlatformMisc::RequestExit(false);
        return;
    }
    if (Dist>8)
    {
        View=FRotator(0,Delta.Rotation().Yaw,0);
        Move->MaxWalkSpeed=FMath::Clamp(Dist*6.,48.,485.);
        AddMovementInput(Delta.GetSafeNormal2D());
        return;
    }
    if (!Move->IsMovingOnGround() || FMath::Abs(Delta.Z)>5) return;
    if (P.Label==TEXT("Guard"))
    {
        const auto* Slide=Slides.Find(LastUsed);
        if (!Slide || !Slide->bOpening || !Occupied(*Slide) || UseSlide(LastUsed))
        {
            UE_LOG(LogTemp,Error,TEXT("Y19 doorway obstruction check failed"));
            FPlatformMisc::RequestExit(false);
            return;
        }
        UE_LOG(LogTemp,Display,TEXT("Y19 doorway protected"));
    }
    else if (P.Label.StartsWith(TEXT("Open")) || P.Label.StartsWith(TEXT("Close")))
    {
        View=FRotator(0,P.Yaw,0);
        if (Testing==INDEX_NONE)
        {
            const int32 Id=LookAtSlide();
            const bool Opening=P.Label.StartsWith(TEXT("Open"));
            const FSlide* Slide=Slides.Find(Id);
            if (!Slide || P.Label.Mid(Opening?4:5)!=Slide->Kind || Slide->bOpening==Opening || !UseSlide(Id))
            {
                UE_LOG(LogTemp,Error,TEXT("Y19 interaction failed %s hit %d at %s"),*P.Label,Id,*GetActorLocation().ToString());
                FPlatformMisc::RequestExit(false);
                return;
            }
            Testing=Id;
            return;
        }
        if (Moving.Contains(Testing)) return;
        if (Slides.FindChecked(Testing).bOpening!=P.Label.StartsWith(TEXT("Open")))
        {
            UE_LOG(LogTemp,Error,TEXT("Y19 obstructed: %s"),*P.Label);
            FPlatformMisc::RequestExit(false);
            return;
        }
        UE_LOG(LogTemp,Display,TEXT("Y19 interaction %s id %d"),*P.Label,Testing);
        LastUsed=Testing;
        Testing=INDEX_NONE;
    }
    else if (P.Label!=TEXT("-"))
    {
        double Pitch=0;
        if (P.Label==TEXT("Outside")) Pitch=11.;
        if (P.Label==TEXT("Corner")) Pitch=12.;
        if (P.Label==TEXT("Courtyard")) Pitch=30.;
        if (P.Label==TEXT("Canopy")) Pitch=12.;
        if (P.Label==TEXT("Bath")) Pitch=-30.;
        if (P.Label==TEXT("Stair") || P.Label==TEXT("Desk")) Pitch=-12.;
        if (P.Label==TEXT("Room") || P.Label==TEXT("Twin")) Pitch=-7.;
        View=FRotator(Pitch,P.Yaw,0);
        const double Now=FPlatformTime::Seconds();
        if (Hold>=55) Timings.Add((Now-LastFrame)*1000);
        LastFrame=Now;
        if (++Hold==32)
            FScreenshotRequest::RequestScreenshot(FPaths::ProjectDir()/TEXT("Preview/Y19")/(TEXT("Y19")+P.Label+TEXT(".png")),false,false);
        if (Hold<155) return;
        Timings.Sort();
        double Sum=0;
        for (double Ms:Timings) Sum+=Ms;
        UE_LOG(LogTemp,Display,TEXT("Y19 sample %s %.1f fps p95 %.2f ms"),*P.Label,1000.*Timings.Num()/Sum,Timings[95]);
        Timings.Reset();
        Hold=0;
    }
    Elapsed=0;
    if (++Target==Route.Num())
    {
        ToggleFlight();
        AddActorWorldOffset(FVector(0,0,250));
        ToggleFlight();
        UE_LOG(LogTemp,Display,TEXT("Y19 walked %d points, landed delta %.1f cm"),Target,FVector::Distance(LastWalk,GetActorLocation()));
        UE_LOG(LogTemp,Display,TEXT("Y19 lighting %d anchors, pool peak %d"),CeilingLights.Num(),LocalLights.Num());
        FPlatformMisc::RequestExit(false);
    }
}
#endif
