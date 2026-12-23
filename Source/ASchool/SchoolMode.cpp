#include "SchoolMode.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/Canvas.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Engine/LevelStreamingDynamic.h"
#include "HAL/PlatformMemory.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"

ASchoolDaylight::ASchoolDaylight()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("DaylightRoot")));
    auto *Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
    Sun->SetupAttachment(GetRootComponent());
    Sun->SetMobility(EComponentMobility::Movable);
    Sun->SetRelativeRotation(FRotator(-27, 31, 0));
    Sun->SetIntensity(6.35f);
    Sun->SetDynamicShadowDistanceMovableLight(9400.f);
    Sun->SetDynamicShadowCascades(3);
    Sun->SetCascadeDistributionExponent(2.5f);
    Sun->SetCascadeTransitionFraction(.22f);
    Sun->SetLightColor(FLinearColor(1.f, .92f, .83f));
    Sun->SetAtmosphereSunLight(true);
    auto *Air = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Air"));
    Air->SetupAttachment(GetRootComponent());
    Air->SetSkyAndAerialPerspectiveLuminanceFactor(FLinearColor(2.45f,2.35f,2.2f));
    auto *Sky = CreateDefaultSubobject<USkyLightComponent>(TEXT("Sky"));
    Sky->SetupAttachment(GetRootComponent());
    Sky->SetMobility(EComponentMobility::Movable);
    Sky->SetIntensity(1.04f);
    Sky->SetLightColor(FLinearColor(1.f,.875f,.69f));
    Sky->SetLowerHemisphereColor(FLinearColor(.205f,.172f,.144f));
    Sky->SetRealTimeCapture(false);
    auto *Mist = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Mist"));
    Mist->SetupAttachment(GetRootComponent());
    Mist->SetFogDensity(.012f);
    Mist->SetStartDistance(3200.f);
}

ASchoolMode::ASchoolMode()
{
    DefaultPawnClass = ASchoolWalker::StaticClass();
    HUDClass = ASchoolHUD::StaticClass();
}

void ASchoolHUD::DrawHUD()
{
    Super::DrawHUD();
    auto *Walker = PlayerOwner ? Cast<ASchoolWalker>(PlayerOwner->GetPawn()) : nullptr;
    if (!Canvas || !Walker || Walker->Scene().sites.empty() || FParse::Param(FCommandLine::Get(), TEXT("ASchoolPreview"))
        || FParse::Param(FCommandLine::Get(), TEXT("ASchoolBench")))
        return;
    const auto &Scene = Walker->Scene();
    const float MidX = Canvas->ClipX * .5f;
    const float MidY = Canvas->ClipY * .5f;
    const FLinearColor Panel(.012f, .036f, .046f, .85f);
    const FLinearColor Gold(1.f, .67f, .27f);
    FString Place = TEXT("OUTDOORS");
    for (int32 I=Scene.multi ? 1 : 0; I<int32(Scene.sites.size()); ++I)
    {
        const auto& P=Scene.sites[I];
        const float X=P.lx(Scene.x,Scene.y), Y=P.ly(Scene.x,Scene.y), Z=Scene.z-P.z;
        if (FMath::Abs(X)>P.a+4.3f || FMath::Abs(Y)>P.b ||
            (FMath::Abs(X)>P.a && FMath::Abs(Y-.5f)>3.6f))
            continue;
        Place = FString::Printf(TEXT("%s  %dF"), UTF8_TO_TCHAR(P.id.c_str()), FMath::RoundToInt(Z / P.height) + 1);
        if (FMath::Abs(X) > P.a)
            Place += TEXT("   STAIRS");
        else if (const auto* Room = Scene.roomAt(X,Y,Z,I))
            Place += FString::Printf(TEXT("   ROOM %d"), Room->number);
        else
            Place += TEXT("   HALL");
        break;
    }
    DrawRect(Panel, 24, 24, 390, 46);
    DrawRect(Gold, 24, 24, 4, 46);
    DrawText(TEXT("ASCHOOL"), Gold, 40, 37, nullptr, 1.2f);
    DrawText(Place, FLinearColor::White, 148, 37, nullptr, 1.2f);
    DrawRect(Panel, MidX - 3, MidY - 3, 6, 6);
    DrawRect(FLinearColor::White, MidX - 2, MidY - 2, 4, 4);
    const int32 Index = Scene.target();
    if (Index >= 0)
    {
        const auto &Box = Scene.boxes[Index];
        const FString Prompt = FString::Printf(TEXT("[E]  %s %s"), Box.open ? TEXT("Close") : TEXT("Open"),
                                               Box.kind == 2 ? TEXT("door") : TEXT("window"));
        DrawRect(Panel, MidX - 94, MidY + 30, 188, 38);
        DrawText(Prompt, Gold, MidX - 76, MidY + 39, nullptr, 1.15f);
    }
    if (Walker->ShowHelp())
    {
        DrawRect(Panel, MidX - 313, Canvas->ClipY - 56, 626, 36);
        const FString Limit = Walker->FrameLimit() ? FString::FromInt(Walker->FrameLimit()) : TEXT("Free");
        DrawText(TEXT("WASD  Walk    Shift  Run    E  Interact    L  Lamps    R  Reset    H  Help    F8  ") + Limit + TEXT(" FPS"),
                 FLinearColor::White, MidX - 296, Canvas->ClipY - 48, nullptr, 1.15f);
    }
}

ASchoolWalker::ASchoolWalker()
{
    PrimaryActorTick.bCanEverTick = true;
    Eyes = CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
    SetRootComponent(Eyes);
    Eyes->FieldOfView = 87;
    Eyes->PostProcessSettings.bOverride_AmbientOcclusionIntensity = true;
    Eyes->PostProcessSettings.AmbientOcclusionIntensity = .59f;
    Eyes->PostProcessSettings.bOverride_AmbientOcclusionRadius = true;
    Eyes->PostProcessSettings.AmbientOcclusionRadius = 57.f;
    bUseControllerRotationYaw = false;
}

static FTransform PlacementTransform(const campus::Placement& P)
{
    return FTransform(FRotator(0,P.angle,0),FVector(P.y,P.x,P.z)*100);
}

static FTransform ObjectTransform(const campus::Box &Item)
{
    // Metres (right, forward, up) to UE centimetres (forward, right, up).
    if (Item.kind == 2 && Item.d > Item.w)
        return FTransform(FRotator(0,90,0), FVector(Item.y,Item.x,Item.z)*100, FVector(Item.w,Item.d,Item.h));
    const float X = Item.x + (Item.open && Item.kind == 2 ? 1.19f : 0.f);
    const float Y = Item.y + (Item.open && Item.kind == 2 ? (Item.y > 0 ? -.04f : .04f) : 0.f);
    return FTransform(FQuat::Identity, FVector(Y, X, Item.z) * 100, FVector(Item.d, Item.w, Item.h));
}

void ASchoolWalker::BeginPlay()
{
    Super::BeginPlay();
    FString Data;
    const FString Path = FPaths::ProjectContentDir() / (GetWorld()->GetMapName().EndsWith(TEXT("Campus"))
                                                            ? TEXT("Generated/campus_ue.scene")
                                                            : GetWorld()->GetMapName().EndsWith(TEXT("Teaching01"))
                                                            ? TEXT("Generated/teaching_01_ue.scene")
                                                            : TEXT("Generated/teaching_01.scene"));
    if (FFileHelper::LoadFileToString(Data, *Path))
    {
        std::istringstream Buffer(TCHAR_TO_UTF8(*Data));
        bLoaded = Model.load(Buffer);
    }
    if (!bLoaded)
    {
        UE_LOG(LogTemp, Error, TEXT("Missing or invalid scene: %s"), *Path);
        return;
    }
    for (int32 I=1;I<int32(Model.sites.size());++I)
        if (Model.sites[I].type=="dorm") { DormSite=I; break; }
    if (Model.sites.size()>1 && FParse::Param(FCommandLine::Get(),TEXT("ASchoolStreamTest"))) TestPhase=0;
    BuildScene();
    UpdateEyes();
    bBenchmark = FParse::Param(FCommandLine::Get(), TEXT("ASchoolBench"));
    if (Model.rooms.empty() && (bBenchmark || FParse::Param(FCommandLine::Get(),TEXT("ASchoolPreview"))))
    {
        UE_LOG(LogTemp,Warning,TEXT("Template camera routes require at least one template building"));
        FPlatformMisc::RequestExit(false);
        return;
    }
    if (bBenchmark || FParse::Param(FCommandLine::Get(), TEXT("ASchoolPreview")))
    {
#if WITH_EDITOR
        FAssetCompilingManager::Get().FinishAllCompilation();
#endif
        PreviewFrame = 0;
    }
    else if (GetWorld()->WorldType == EWorldType::Game)
        GEngine->SetMaxFPS(MaxFPS);
    else
        MaxFPS = 0;
}

void ASchoolWalker::BuildScene()
{
    TArray<AActor*> Imported;
    UGameplayStatics::GetAllActorsOfClassWithTag(this,AStaticMeshActor::StaticClass(),TEXT("ASchoolGenerated"),Imported);
    UE_LOG(LogTemp, Display, TEXT("ASchool: %d imported sections, %d rooms"),Imported.Num(),int32(Model.rooms.size()));
    if (!UGameplayStatics::GetActorOfClass(this, ASchoolDaylight::StaticClass()))
        GetWorld()->SpawnActor<ASchoolDaylight>();
    UnitCube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
    Glass=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/ASchool/Generated/Materials/M_Glass.M_Glass"));
    Door=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/ASchool/Generated/Materials/M_Oak.M_Oak"));
    Knob=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/ASchool/Generated/Materials/M_Brass.M_Brass"));
    Zones.SetNum(int32(Model.sites.size()));
    for (const auto& Box : Model.boxes)
        if (Box.site==0 && Box.tag=="streetlight")
            StreetHeads.Emplace(Box.y*100,Box.x*100,Box.z*100);
    UE_LOG(LogTemp,Display,TEXT("ASchool street lamps: %d heads, up to 6 local lights"),StreetHeads.Num());
    bAllDetail=FParse::Param(FCommandLine::Get(),TEXT("ASchoolAll"));
    for (int32 I=Model.multi ? 1 : 0; I<Zones.Num(); ++I)
    {
        if (!Model.streaming)
        {
            Activate(I,!Imported.IsEmpty());
            continue;
        }
        const FName Key(*FString::Printf(TEXT("ASchoolProxy_%d"),I));
        const FName CoverKey(*FString::Printf(TEXT("ASchoolCover_%d"),I));
        for (auto* Actor:Imported)
        {
            if (Actor->ActorHasTag(Key)) Zones[I].Proxy=Actor;
            if (Actor->ActorHasTag(CoverKey))
                Zones[I].Cover=CastChecked<AStaticMeshActor>(Actor)->GetStaticMeshComponent();
        }
        if (!Zones[I].Proxy.IsValid() || !Zones[I].Cover.IsValid())
            UE_LOG(LogTemp,Error,TEXT("Missing campus shell %d"),I);
    }
    UpdateZones();
    RefreshLights();
}

void FSchoolZone::SetCoverage(float Value)
{
    if (!Cover.IsValid() || Coverage==Value) return;
    if ((Value==0.f)!=(Coverage==0.f)) Cover->SetVisibility(Value>0.f);
    Coverage=Value;
    if (Value>0.f)
        Cover->SetScalarParameterValueOnMaterials(TEXT("Coverage"),Value);
}

void ASchoolWalker::UpdateZones()
{
    if (!Model.streaming) return;
    int32 Candidate=INDEX_NONE, Active=0, Pending=0;
    float Best=MAX_flt;
    for (int32 I=1; I<Zones.Num(); ++I)
    {
        auto& Zone=Zones[I];
        const auto& P=Model.sites[I];
        auto* Level=Zone.Level.Get();
        const bool Wanted=bAllDetail || Model.wantsDetail(I,Level!=nullptr);
        if (!Level)
        {
            const float D=P.distance(Model.x,Model.y);
            if (Wanted && !Zone.bFailed && D<Best) { Best=D; Candidate=I; }
            continue;
        }
        if (Level->GetLevelStreamingState()==ELevelStreamingState::FailedToLoad)
        {
            UE_LOG(LogTemp,Error,TEXT("ASchool failed to stream %s"),UTF8_TO_TCHAR(P.id.c_str()));
            Zone.bFailed=true;
        }
        if (!Wanted || Zone.bFailed)
        {
            Zone.SetCoverage(1.f);
            Level->SetShouldBeVisible(false);
            if (Level->IsLevelVisible()) continue;
            if (Zone.Proxy.IsValid()) Zone.Proxy->SetActorHiddenInGame(false);
            if (Zone.Runtime.IsValid()) Zone.Runtime->Destroy();
            Level->SetShouldBeLoaded(false);
            Level->SetIsRequestingUnloadAndRemoval(true);
            const auto Proxy=Zone.Proxy;
            const auto Cover=Zone.Cover;
            const bool Failed=Zone.bFailed;
            Zone=FSchoolZone{};
            Zone.Proxy=Proxy;
            Zone.Cover=Cover;
            Zone.bFailed=Failed;
            ++ReleaseCount;
            continue;
        }
        Level->SetShouldBeVisible(true);
        if (!Level->IsLevelVisible()) { ++Pending; continue; }
        if (!Zone.Runtime.IsValid())
        {
            Activate(I,true);
            if (Zone.Proxy.IsValid()) Zone.Proxy->SetActorHiddenInGame(true);
            ++LoadCount;
        }
        // Geometry is ready before the window infill starts to dissolve.
        // Cap the rate for late loads, resets and sudden changes of direction.
        const float Distance=P.distance(Model.x,Model.y);
        float Target=Model.coverage(Distance);
        if (bAllDetail) Target=0.f;
        if (PreviewFrame>=700 && PreviewFrame<1000 && !bBenchmark)
            Target=PreviewFrame<800 ? 1.f : PreviewFrame<900 ? .5f : 0.f;
        const float Dt=FMath::Min(GetWorld()->GetDeltaSeconds(),.033f);
        Zone.SetCoverage(FMath::FInterpConstantTo(Zone.Coverage,Target,Dt,3.5f));
        ++Active;
    }
    PeakZones=FMath::Max(PeakZones,Active);
    // Queue the nearest request first. Never block a game tick on disk I/O.
    if (Candidate!=INDEX_NONE && Pending<2)
    {
        const auto& P=Model.sites[Candidate];
        FTransform Transform=PlacementTransform(P);
        Transform.SetScale3D(FVector(1,1,P.scaleZ));
        const FString Package=P.type=="dorm" ? TEXT("/Game/ASchool/Campus/DormDetail")
                                             : TEXT("/Game/ASchool/Campus/TeachingDetail");
        ULevelStreamingDynamic::FLoadLevelInstanceParams Params(GetWorld(),Package,Transform);
        bool Success=false;
        auto& Zone=Zones[Candidate];
        Zone.Level=ULevelStreamingDynamic::LoadLevelInstance(Params,Success);
        if (!Success || !Zone.Level.IsValid())
        {
            Zone.bFailed=true;
            UE_LOG(LogTemp,Error,TEXT("Missing detail level %s"),*Package);
        }
    }
}

void ASchoolWalker::UpdateLeaf(int32 Index,bool bCreate)
{
    const auto& Item=Model.boxes[Index];
    auto& Zone=Zones[Item.site];
    if (!Zone.Runtime.IsValid()) return;
    auto* Batch=Item.kind==2 ? Zone.Doors : Zone.Panes;
    FTransform Leaf=ObjectTransform(Item)*PlacementTransform(Model.sites[Item.site]);
    FTransform Grip=FTransform(FQuat::Identity,FVector(0,-34.5,-4),FVector(2.6,.038,.105))*Leaf;
    if (Item.open && (Item.kind==3 || Item.pocket))
    {
        Leaf.SetScale3D(FVector::ZeroVector);
        Grip.SetScale3D(FVector::ZeroVector);
    }
    if (bCreate)
    {
        Zone.Slots.Add(Index,Batch->AddInstance(Leaf,true));
        if (Item.kind==2) Zone.Handles->AddInstance(Grip,true);
    }
    else
    {
        const int32 Slot=Zone.Slots.FindChecked(Index);
        Batch->UpdateInstanceTransform(Slot,Leaf,true,true,true);
        if (Item.kind==2) Zone.Handles->UpdateInstanceTransform(Slot,Grip,true,true,true);
    }
}

void ASchoolWalker::Activate(int32 Index,bool bDetailed)
{
    auto& Zone=Zones[Index];
    const auto& Building=Model.sites[Index];
    AActor *Site = GetWorld()->SpawnActor<AActor>();
    Site->SetOwner(this);
    Zone.Runtime=Site;
    LastLightEye=FVector(0,0,-10000);
    auto* Cube=UnitCube.Get();
    auto *Sphere = bDetailed ? nullptr : LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    auto NewBatch=[Site,Cube](UMaterialInterface* Paint,bool Shadow)
    {
        auto* Batch=NewObject<UInstancedStaticMeshComponent>(Site);
        Batch->SetStaticMesh(Cube);
        if (Paint) Batch->SetMaterial(0,Paint);
        Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Batch->SetCastShadow(Shadow);
        return Batch;
    };
    Zone.Doors=NewBatch(Door,true);
    Zone.Panes=NewBatch(Glass,false);
    Zone.Handles=NewBatch(Knob,false);
    Zone.Handles->SetCullDistances(0,2500);
    TMap<FString, UInstancedStaticMeshComponent *> Batches;
    TMap<FString, UMaterialInstanceDynamic *> Palette;
    for (int32 I = Building.firstBox; I < Building.endBox; ++I)
    {
        const auto &Item = Model.boxes[I];
        if (Item.kind==2 || Item.kind==3) { UpdateLeaf(I,true); continue; }
        if (bDetailed)
            continue;
        const FString Tint(UTF8_TO_TCHAR(Item.color.c_str()));
        const FString Batch = Tint + (Item.kind == 4 ? TEXT("_sphere") : TEXT("_cube"));
        auto *&Paint = Palette.FindOrAdd(Tint);
        if (!Paint)
        {
            Paint = UMaterialInstanceDynamic::Create(Cube->GetMaterial(0), Site);
            Paint->SetVectorParameterValue(TEXT("Color"), FLinearColor::FromSRGBColor(FColor::FromHex(Tint)));
        }
        auto *&Instances = Batches.FindOrAdd(Batch);
        if (!Instances)
        {
            Instances = NewObject<UInstancedStaticMeshComponent>(Site);
            Instances->SetStaticMesh(Item.kind == 4 ? Sphere : Cube);
            Instances->SetMaterial(0, Paint);
            Instances->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Instances->RegisterComponent();
        }
        Instances->AddInstance(ObjectTransform(Item) * PlacementTransform(Model.sites[Item.site]), true);
    }
    Zone.Doors->RegisterComponent();
    Zone.Panes->RegisterComponent();
    Zone.Handles->RegisterComponent();
    const FTransform WorldFrame=PlacementTransform(Building);
    auto AddSource = [&](const campus::Placement& P,const FVector& At,FRotator Aim,
                          float Width,float Height,float Radius,bool bWindow,bool bHall=false)
    {
        const float Base=P.z+FMath::FloorToInt(At.Z/(100.*P.height))*P.height;
        Zone.Lights.Add(FSchoolLamp{WorldFrame.TransformPosition(At),WorldFrame.TransformRotation(Aim.Quaternion()),
                        Base*100.f+162.f,Width,Height,Radius,bWindow,bHall});
    };
    for (int32 J=Building.firstRoom; J<Building.endRoom; ++J)
    {
        const auto& Room=Model.rooms[J];
        const auto& P=Building;
        if (FMath::Abs(Room.y)+Room.depth*.5f < P.b-.05f)
            continue;
        const float Side = FMath::Sign(Room.y);
        const FVector At(Side*(P.b-.21f)*100, Room.x*100, (Room.z+1.9f)*100);
        AddSource(P,At,FRotator(-9, Side > 0 ? 180 : 0, 0), Room.width*71.25f, 155.f, 680.f, true);
    }
    TSet<FIntVector> Fixtures;
    for (int32 J=Building.firstBox; J<Building.endBox; ++J)
    {
        const auto& Item=Model.boxes[J];
        if (Item.material != 7 || Item.w < 1.f)
            continue;
        const auto& P=Model.sites[Item.site];
        const bool bHall = Item.tag=="hall" || (Item.tag=="-" && FMath::Abs(Item.y)<P.hall);
        const bool bPlannedRoom = Item.tag=="room";
        float X = Item.x;
        float Width = Item.w*100.f;
        if (!bHall && !bPlannedRoom)
        {
            const auto* Room = Model.roomAt(X,Item.y,Item.z-P.height+.25f,Item.site);
            const float Bank = Room ? Room->width*.25f : Item.w;
            // Measure inward from either facade. Fixture centres are at 1, 2 and 3 quarter widths.
            const float Slot = FMath::Fmod(P.a - FMath::Abs(X), 4.f*Bank);
            if (FMath::IsNearlyEqual(Slot, 2.f*Bank, .005f))
                continue;
            X += FMath::Sign(X) * (Slot < 2.f*Bank ? -.12f : .12f) * Bank;
            Width = Bank*123.f;
        }
        const FVector At = FVector(Item.y, X, Item.z - Item.h * .5f - .04f) * 100;
        const FIntVector Key(PlacementTransform(P).TransformPosition(At));
        if (Fixtures.Contains(Key))
            continue;
        Fixtures.Add(Key);
        AddSource(P,At,FRotator(-90,0,0), Width,
                  Item.d*100.f, bHall ? 575.f : 475.f, false,bHall);
    }
}

// Registered on the walker, unattached and positioned in world space. Bound the
// rendering cost independently of the number of luminaires on campus.
void ASchoolWalker::RefreshStreetLights(const FVector& Eye)
{
    if (StreetHeads.IsEmpty() || FVector::DistSquared(Eye,LastStreetEye)<900.) return;
    LastStreetEye=Eye;
    TArray<TPair<double,int32>,TInlineAllocator<32>> Nearby;
    if (bStreetLights)
        for (int32 I=0;I<StreetHeads.Num();++I)
        {
            const double D2=FVector::DistSquared(Eye,StreetHeads[I]);
            if (D2<3100.*3100.) Nearby.Emplace(D2,I);
        }
    Nearby.Sort([](const auto& A,const auto& B){return A.Key<B.Key;});
    const int32 Count=FMath::Min(Nearby.Num(),6);
    const float Edge=Nearby.Num()>6 ? float(FMath::Sqrt(Nearby[6].Key)) : 3100.f;
    for (int32 I=0;I<Count;++I)
    {
        if (StreetPool.Num()<=I)
        {
            auto* Lamp=NewObject<USpotLightComponent>(this);
            Lamp->SetMobility(EComponentMobility::Movable);
            Lamp->SetCastShadows(false);
            Lamp->SetIntensityUnits(ELightUnits::Candelas);
            Lamp->SetAttenuationRadius(950.f);
            Lamp->SetInnerConeAngle(31.f);
            Lamp->SetOuterConeAngle(53.f);
            Lamp->SetLightColor(FLinearColor(1.f,.81f,.58f));
            Lamp->SetVolumetricScatteringIntensity(0.f);
            Lamp->SetSpecularScale(.2f);
            Lamp->SetWorldRotation(FRotator(-90.,0.,0.));
            Lamp->RegisterComponent();
            StreetPool.Add(Lamp);
        }
        auto* Lamp=StreetPool[I].Get();
        Lamp->SetWorldLocation(StreetHeads[Nearby[I].Value]);
        Lamp->SetIntensity(64.f*(1.f-FMath::SmoothStep(Edge-580.f,Edge,float(FMath::Sqrt(Nearby[I].Key)))));
        Lamp->SetVisibility(true);
    }
    for (int32 I=Count;I<StreetPool.Num();++I) StreetPool[I]->SetVisibility(false);
}

void ASchoolWalker::RefreshLights()
{
    const FVector Eye(Model.y * 100, Model.x * 100, Model.eye * 100);
    RefreshStreetLights(Eye);
    if (FVector::DistSquared(Eye, LastLightEye) < 9.0)
        return;
    LastLightEye = Eye;
    for (auto& Zone:Zones)
    for (auto& Source:Zone.Lights)
    {
        const FVector Offset=Source.Position-Eye;
        const bool bHall=Source.bHall, bWindow=Source.bWindow;
        const float Dz=FMath::Abs(Source.EyeZ-float(Eye.Z));
        float Gain = 1.f - FMath::SmoothStep(120.f, 265.f, Dz);
        if (Gain > 0.f)
            Gain *= 1.f - FMath::SmoothStep(bHall ? 2200.f : 920.f, bHall ? 3500.f : 1650.f, float(Offset.Size2D()));
        const float Power = Gain * (bWindow ? 7.8f : bHall ? 10.4f : 8.3f);
        const bool bActive = Power > .01f;
        auto*& Light=Source.Component;
        if (!Light)
        {
            if (!bActive || !Zone.Runtime.IsValid()) continue;
            Light=NewObject<URectLightComponent>(Zone.Runtime.Get());
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetCastShadows(false);
            Light->SetIntensityUnits(ELightUnits::Candelas);
            Light->SetIntensity(Power);
            Light->SetLightColor(bWindow ? FLinearColor(1.f,.95f,.88f) : FLinearColor(1.f,.91f,.79f));
            Light->SetSpecularScale(bWindow ? .12f : .27f);
            Light->SetVolumetricScatteringIntensity(0.f);
            Light->SetSourceWidth(Source.Width);
            Light->SetSourceHeight(Source.Height);
            Light->SetAttenuationRadius(Source.Radius);
            Light->SetWorldLocationAndRotation(Source.Position,Source.Rotation);
            Light->RegisterComponent();
        }
        if (bActive && (!Light->IsVisible() || FMath::Abs(Light->Intensity - Power) > .015f))
            Light->SetIntensity(Power);
        if (Light->IsVisible() != bActive)
            Light->SetVisibility(bActive);
    }
}

void ASchoolWalker::UpdateEyes()
{
    SetActorLocationAndRotation(
        FVector(Model.y, Model.x, Model.eye) * 100,
        FRotator(FMath::RadiansToDegrees(Model.pitch), FMath::RadiansToDegrees(Model.yaw), 0));
}

// Capture actual game views with the same glass, lighting and imported meshes as Play.
// Leave time for streaming and temporal antialiasing after each camera cut.
void ASchoolWalker::PlaceView(int32 Site)
{
    const auto& P=Model.sites[Site];
    const float X=Model.x,Y=Model.y;
    Model.x=P.gx(X,Y);
    Model.y=P.gy(X,Y);
    Model.eye+=P.z;
    Model.yaw+=FMath::DegreesToRadians(P.angle);
}

void ASchoolWalker::TickPreview()
{
    if (FScreenshotRequest::IsScreenshotRequested())
        return;
    if (PreviewFrame % 100 == 0)
    {
        const bool bInside = PreviewFrame == 100;
        int32 Site=Model.multi ? 1 : 0;
        FVector Target(0, 0, Model.height * Model.floors * .44f);
        Model.x = -.86f;
        Model.y = -Model.b - 32.f;
        Model.eye = 2.16f;
        if (bInside)
        {
            const auto* Room = &Model.rooms.front();
            for (const auto& Candidate : Model.rooms)
                if (Candidate.site==Site && Candidate.z == 0 && Candidate.y < 0 && Candidate.x < 0 && Candidate.x > Room->x)
                    Room = &Candidate;
            const float Width = Room->width;
            Model.x = Room->x + Width * .5f - .55f;
            const float Side = Room->doorY > Room->y ? -1.f : 1.f;
            Model.y = Room->y + Side*(Room->depth*.5f-.53f);
            Model.eye = Room->z+1.65f;
            Target = FVector(Room->y-Side*Room->depth*.5f, Room->x - Width*.08f, Room->z+1.33);
        }
        if (PreviewFrame == 200)
        {
            // Stand in the first side passage, using the door normal rather than a room id.
            const auto* Room = &Model.rooms.front();
            for (const auto& Candidate : Model.rooms)
                if (Candidate.site==Site && FMath::IsNearlyEqual(FMath::Abs(Candidate.doorX-Candidate.x),Candidate.width*.5f,.01f))
                {
                    Room=&Candidate;
                    break;
                }
            const bool bVertical = FMath::IsNearlyEqual(FMath::Abs(Room->doorX-Room->x),Room->width*.5f,.01f);
            Model.x = Room->doorX + (bVertical ? FMath::Sign(Room->doorX-Room->x)*1.1f : 0.f);
            Model.y = Room->doorY + (bVertical ? -3.0f : FMath::Sign(Room->doorY-Room->y)*1.1f);
            Model.eye = Room->z+1.62f;
            Target = FVector(Room->doorY+(bVertical ? 5.f : 0.f),bVertical ? Model.x : Room->doorX+5.f,Model.eye);
        }
        if (PreviewFrame == 300)
        {
            Site=0;
            Model.x=Model.spawnX-17.f; Model.y=Model.spawnY-5.f; Model.eye=21.f;
            Target=FVector(0,6,5);
        }
        if (PreviewFrame>=400 && PreviewFrame<600)
        {
            Site=DormSite;
            const auto& P=Model.sites[Site];
            Model.x=-.9f; Model.y=-P.b-29.f; Model.eye=2.8f;
            Target=FVector(0,0,P.floors*P.height*.45f);
            if (PreviewFrame==500)
                for (const auto& Room : Model.rooms)
                    if (Room.site==Site)
                    {
                        Model.x=Room.x-.36f; Model.y=-P.hall-.98f; Model.eye=1.62f;
                        Target=FVector(-P.b,Room.x+.28f,1.23);
                        break;
                    }
        }
        if (PreviewFrame==600)
        {
            Site=0;
            Model.x=-171.f; Model.y=-289.f; Model.eye=185.f;
            Target=FVector(-38,-14,0);
        }
        if (PreviewFrame>=1000)
        {
            Site=0;
            Model.x=-70.f; Model.y=-39.82f; Model.eye=1.68f;
            Target=FVector(-25,-69,-1.5);
            if (PreviewFrame==1100)
            {
                Model.x=54.5f; Model.y=20.2f;
                Target=FVector(37,53,-1.65);
            }
            if (PreviewFrame==1300)
            {
                Model.x=-126.f; Model.y=-82.f; Model.eye=46.f;
                Target=FVector(-26,-151,1);
            }
            if (PreviewFrame==1400)
            {
                Model.x=-147.f; Model.y=-40.f; Model.eye=1.68f;
                Target=FVector(-12,-161,4.8);
            }
            if (PreviewFrame==1500)
            {
                Model.x=-147.f; Model.y=-114.f; Model.eye=18.f;
                Target=FVector(-87,-163,0.);
            }
            if (PreviewFrame==1600)
            {
                Model.x=-9.f; Model.y=-26.f; Model.eye=10.f;
                Target=FVector(-2,-8,1.9);
            }
            if (PreviewFrame==1700)
            {
                Model.x=-147.f; Model.y=-69.f; Model.eye=1.68f;
                Target=FVector(-36,-154,2.);
            }
            if (PreviewFrame==1200)
            {
                Model.x=-81.f; Model.y=-57.f; Model.eye=7.f;
                Target=FVector(-40,-68,0);
            }
        }
        else if (PreviewFrame>=700)
        {
            Model.y=-Model.b-40.f;
            Model.eye=3.f;
        }
        const FRotator View = (Target - FVector(Model.y, Model.x, Model.eye)).Rotation();
        Model.yaw = float(FMath::DegreesToRadians(View.Yaw));
        Model.pitch = float(FMath::DegreesToRadians(View.Pitch));
        Eyes->FieldOfView = PreviewFrame==600 ? 84.f : PreviewFrame==500 ? 96.f : bInside ? 81.2f : 76.1f;
        PlaceView(Site);
        UpdateEyes();
    }
    UpdateZones();
    RefreshLights();
    if (PreviewFrame % 100 == 90)
    {
        const TCHAR* Views[]={TEXT("UE_Exterior.png"),TEXT("UE_Room.png"),TEXT("UE_Passage.png"),
                             TEXT("UE_Campus.png"),TEXT("UE_Dorm.png"),TEXT("UE_DormRoom.png"),TEXT("UE_District.png"),
                             TEXT("UE_Far.png"),TEXT("UE_Blend.png"),TEXT("UE_Near.png"),
                             TEXT("UE_WestRiver.png"),TEXT("UE_EastRiver.png"),TEXT("UE_RiverBridge.png"),
                             TEXT("UE_Streets.png"),TEXT("UE_WestHall.png"),TEXT("UE_Parking.png"),
                             TEXT("UE_Plaza.png"),TEXT("UE_Boulevard.png")};
        const FString Name=Views[PreviewFrame/100];
        const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Preview") / Name);
        FScreenshotRequest::RequestScreenshot(Path, false, false, false);
    }
    const int32 StreetEnd=StreetHeads.IsEmpty() ? 1500 : 1800;
    if (++PreviewFrame == (DormSite ? (Model.rivers.empty() ? 1000 : (Model.wallGrid.empty() ? 1300 : StreetEnd)) : Model.multi ? 400 : Model.planned ? 300 : 200))
        FPlatformMisc::RequestExit(false);
}

// Repeatable indoor route. Capture static frames separately from the timed movement.
void ASchoolWalker::TickBenchmark()
{
    if (FScreenshotRequest::IsScreenshotRequested())
        return;
    constexpr int32 FramesPerView = 640;
    const int32 Views=DormSite ? (Model.rivers.empty() ? 4 : (Model.wallGrid.empty() ? 6 : 7)) : Model.multi ? 3 : 2;
    if (PreviewFrame>=FramesPerView*Views)
    {
        TickTraversal();
        return;
    }
    const int32 Route=PreviewFrame/FramesPerView;
    const bool bHall = Route==1;
    const int32 Frame = PreviewFrame % FramesPerView;
    const TCHAR* Names[]={TEXT("Class"),TEXT("Hall"),TEXT("Campus"),TEXT("Dorm"),TEXT("West"),TEXT("East"),TEXT("Street")};
    const TCHAR* View=Names[Route];
    const double Now = FPlatformTime::Seconds();
    if (Frame > 270 && Frame <= 630)
        FrameTimes.Add(1000.0 * (Now - LastSample));
    LastSample = Now;
    if (Frame == 630)
    {
        FrameTimes.Sort();
        const int32 P95 = FMath::CeilToInt(FrameTimes.Num() * .95) - 1;
        double Total = 0;
        for (double Ms : FrameTimes)
            Total += Ms;
        UE_LOG(LogTemp, Display, TEXT("ASchoolBench %s: %d frames, mean %.2f ms, p95 %.2f ms, %.1f fps"),
            View, FrameTimes.Num(), Total / FrameTimes.Num(), FrameTimes[P95], 1000.0 * FrameTimes.Num() / Total);
        FrameTimes.Reset();
    }
    const float Travel = .5f - .5f * FMath::Cos(2.f * PI * FMath::Clamp((Frame - 270) / 360.f, 0.f, 1.f));
    Model.x = bHall ? Model.a * (Travel - .7f) : Model.rooms.front().x;
    Model.y = bHall ? 0.f : -Model.b + .65f + Travel * (Model.b - Model.c - 2.4f);
    Model.eye = 1.65f;
    Model.yaw = bHall ? HALF_PI : 0.f;
    Model.pitch = bHall ? .06f : .11f;
    if (Route==2)
    {
        // Keep the original V0.3.3 outdoor route when benchmarking the new campus.
        const bool Original=Model.rivers.empty();
        Model.x=Original ? Model.spawnX : -8.f;
        Model.y=(Original ? Model.spawnY : -38.f)+Travel*19.f;
        Model.yaw=FMath::DegreesToRadians(Original ? Model.spawnYaw : 18.f)+Travel*.5f;
    }
    else if (Route==3)
    {
        const auto& P=Model.sites[DormSite];
        for (const auto& Room:Model.rooms)
            if (Room.site==DormSite)
            {
                Model.x=Room.x; Model.y=-P.hall-1.2f-Travel*2.6f;
                Model.eye=P.z+1.62f; Model.yaw=PI+FMath::DegreesToRadians(P.angle);
                Model.x=P.gx(Room.x,Model.y); Model.y=P.gy(Room.x,Model.y);
                Model.pitch=-.06f;
                break;
            }
    }
    else if (Route==6)
    {
        Model.x=-149.f-10.f*Travel;
        Model.y=-68.f+43.f*Travel;
        Model.yaw=-.25f; Model.pitch=.055f;
    }
    else if (Route>=4)
    {
        Model.x=(Route==4 ? -70.f : 54.5f)+(Travel-.5f)*8.f;
        Model.y=Route==4 ? -39.9f : 20.1f;
        Model.pitch=-.18f;
    }
    else if (Model.multi) PlaceView(1);
    UpdateEyes();
    UpdateZones();
    RefreshLights();
    if (Frame >= 180 && Frame <= 240 && Frame % 20 == 0)
    {
        const FString Name = FString::Printf(TEXT("Bench_%s_%d.png"), View, Frame);
        FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(
            FPaths::ProjectDir() / TEXT("Preview") / Name), false, false, false);
    }
    if (++PreviewFrame == FramesPerView * Views)
    {
        if (!Model.streaming) FPlatformMisc::RequestExit(false);
        else PreviewFrame=FramesPerView*7;
    }
}

// Fixed-distance sweep along the west avenue. Include level changes and GC
// in the timing, but exclude the initial camera cut and shader warm-up.
void ASchoolWalker::TickTraversal()
{
    const int32 Frame=PreviewFrame-7*640;
    constexpr int32 Warmup=300, Samples=1800;
    const double Now=FPlatformTime::Seconds();
    if (Frame==Warmup)
    {
        PeakZones=0;
        LoadCount=ReleaseCount=0;
    }
    if (Frame>Warmup) FrameTimes.Add(1000.*(Now-LastSample));
    LastSample=Now;
    if (Frame==Warmup+Samples)
    {
        FrameTimes.Sort();
        double Total=0;
        int32 Slow=0, Active=0, Errors=0;
        for (double Ms:FrameTimes) { Total+=Ms; Slow+=Ms>16.667; }
        for (const auto& Zone:Zones)
        {
            Active+=Zone.Runtime.IsValid();
            Errors+=Zone.bFailed;
        }
        const auto Memory=FPlatformMemory::GetStats();
        UE_LOG(LogTemp,Display,TEXT("ASchoolBench Avenue: %d frames, mean %.2f ms, p95 %.2f ms, %.1f fps, p99 %.2f ms, max %.2f ms, over16=%d"),
            Samples,Total/Samples,FrameTimes[Samples*95/100-1],1000.*Samples/Total,
            FrameTimes[Samples*99/100-1],FrameTimes.Last(),Slow);
        UE_LOG(LogTemp,Display,TEXT("ASchoolStream all=%d active=%d peak=%d loaded=%d released=%d errors=%d workingMiB=%llu peakMiB=%llu"),
            int32(bAllDetail),Active,PeakZones,LoadCount,ReleaseCount,Errors,
            (uint64)(Memory.UsedPhysical>>20),(uint64)(Memory.PeakUsedPhysical>>20));
        FPlatformMisc::RequestExit(false);
        return;
    }
    const float T=FMath::Max(Frame-Warmup,0)/float(Samples-1);
    Model.x=-80.f; Model.y=-151.f+289.f*T;
    Model.eye=1.62f; Model.yaw=-.3f+.5f*FMath::Sin(T*PI*5.f); Model.pitch=.12f;
    UpdateEyes();
    UpdateZones();
    RefreshLights();
    ++PreviewFrame;
}

// Exercise real level instances and the visual state of the instanced leaves.
void ASchoolWalker::TickStreamTest()
{
    auto Fail=[](const TCHAR* Reason) {
        UE_LOG(LogTemp,Error,TEXT("ASchoolStreamTest failed: %s"),Reason);
        FPlatformMisc::RequestExit(false);
    };
    if (!Model.streaming || ++TestFrames>1800) { Fail(TEXT("timeout or missing scene")); return; }
    const int32 I=DormSite ? DormSite : 1;
    auto& Zone=Zones[I];
    const auto& P=Model.sites[I];
    Model.x=TestPhase==1 ? (P.x>=0 ? -170.f : 170.f) : P.x;
    Model.y=TestPhase==1 ? (P.y>=0 ? -155.f : 155.f) : P.y;
    Model.eye=P.z+1.62f;
    UpdateEyes();
    UpdateZones();
    RefreshLights();
    if (!Zone.Proxy.IsValid() || Zone.bFailed) { Fail(TEXT("proxy or level")); return; }
    if (TestPhase==1)
    {
        if (Zone.Runtime.IsValid() || Zone.Level.IsValid() ||
            (OldLevel.IsValid() && OldLevel->HasLoadedLevel())) return;
        if (Zone.Proxy->IsHidden() || Zone.Coverage!=1.f || !Zone.Cover.IsValid() || !Zone.Cover->IsVisible()) { Fail(TEXT("shell not restored")); return; }
        TestPhase=2;
        return;
    }
    if (!Zone.Runtime.IsValid() || Zone.Coverage>0.f) return;
    if (!Zone.Proxy->IsHidden() || !Zone.Level->IsLevelVisible()) { Fail(TEXT("overlapping shell")); return; }
    for (int32 Kind:{2,3})
    {
        int32 Id=P.firstBox;
        while (Id<P.endBox && Model.boxes[Id].kind!=Kind) ++Id;
        if (Id==P.endBox || !Zone.Slots.Contains(Id)) { Fail(TEXT("missing leaf")); return; }
        if (TestPhase==0)
        {
            if (!Model.toggle(Id)) { Fail(TEXT("toggle")); return; }
            UpdateLeaf(Id,false);
        }
        const auto& Item=Model.boxes[Id];
        FTransform Actual;
        auto* Mesh=Kind==2 ? Zone.Doors : Zone.Panes;
        FTransform Expected=ObjectTransform(Item)*PlacementTransform(P);
        if (Kind==3 || Item.pocket) Expected.SetScale3D(FVector::ZeroVector);
        if (!Item.open || !Mesh->GetInstanceTransform(Zone.Slots.FindChecked(Id),Actual,true) ||
            !Actual.GetLocation().Equals(Expected.GetLocation(),.1) ||
            !Actual.GetScale3D().Equals(Expected.GetScale3D(),.001))
        {
            Fail(TEXT("door or window transform"));
            return;
        }
    }
    if (TestPhase==0) { OldLevel=Zone.Level; TestPhase=1; return; }
    UE_LOG(LogTemp,Display,TEXT("ASchoolStreamTest PASS: load, open, unload, far shell, reload, door and pane restored"));
    FPlatformMisc::RequestExit(false);
}

void ASchoolWalker::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    auto *PC = Cast<APlayerController>(GetController());
    if (!bLoaded || !PC)
        return;
    if (TestPhase>=0) { TickStreamTest(); return; }
    if (PreviewFrame >= 0)
    {
        if (bBenchmark)
            TickBenchmark();
        else
            TickPreview();
        return;
    }
    if (PC->WasInputKeyJustPressed(EKeys::Escape) && GetWorld()->WorldType == EWorldType::Game)
    {
        FPlatformMisc::RequestExit(false);
        return;
    }
    // Use unscaled device deltas: UE's axis sensitivity would scale the turn speed a second time.
    const float DX = PC->PlayerInput ? PC->PlayerInput->GetRawKeyValue(EKeys::MouseX) : 0.f;
    const float DY = PC->PlayerInput ? PC->PlayerInput->GetRawKeyValue(EKeys::MouseY) : 0.f;
    Model.yaw += DX * campus::lookSensitivity;
    Model.pitch = FMath::Clamp(Model.pitch + DY * campus::lookSensitivity, -1.44f, 1.44f);
    if (PC->WasInputKeyJustPressed(EKeys::R))
        Model.reset();
    if (PC->WasInputKeyJustPressed(EKeys::H))
        bHelp = !bHelp;
    if (PC->WasInputKeyJustPressed(EKeys::L))
    {
        bStreetLights=!bStreetLights;
        LastStreetEye=FVector(0,0,-10000);
    }
    if (PC->WasInputKeyJustPressed(EKeys::F8) && GetWorld()->WorldType == EWorldType::Game)
    {
        MaxFPS = MaxFPS == 60 ? 90 : (MaxFPS == 90 ? 0 : 60);
        GEngine->SetMaxFPS(MaxFPS);
    }
    const float DT = FMath::Min(DeltaTime, .08f);
    Model.walk(PC->IsInputKeyDown(EKeys::W) - PC->IsInputKeyDown(EKeys::S),
               PC->IsInputKeyDown(EKeys::D) - PC->IsInputKeyDown(EKeys::A),
               DT * (PC->IsInputKeyDown(EKeys::LeftShift) ? 5.f : 2.7f), DT);
    UpdateZones();
    RefreshLights();
    if (PC->WasInputKeyJustPressed(EKeys::E))
    {
        const int32 Id = Model.target();
        if (!Model.toggle(Id))
        {
            UpdateEyes();
            return;
        }
        UpdateLeaf(Id,false);
    }
    UpdateEyes();
}
