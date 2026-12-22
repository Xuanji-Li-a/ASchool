#include "SchoolMode.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/Canvas.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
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
    if (!Canvas || !Walker || Walker->Scene().rooms.empty() || FParse::Param(FCommandLine::Get(), TEXT("ASchoolPreview"))
        || FParse::Param(FCommandLine::Get(), TEXT("ASchoolBench")))
        return;
    const auto &Scene = Walker->Scene();
    const float MidX = Canvas->ClipX * .5f;
    const float MidY = Canvas->ClipY * .5f;
    const FLinearColor Panel(.012f, .036f, .046f, .85f);
    const FLinearColor Gold(1.f, .67f, .27f);
    FString Place = TEXT("OUTDOORS");
    if (FMath::Abs(Scene.x) < Scene.a + 4.3f && FMath::Abs(Scene.y) < Scene.b)
    {
        Place = FString::Printf(TEXT("%dF"), FMath::RoundToInt(Scene.z / Scene.height) + 1);
        if (FMath::Abs(Scene.x) > Scene.a)
            Place += TEXT("   STAIRS");
        else if (FMath::Abs(Scene.y) > Scene.c)
        {
            const float HalfWidth = Scene.a + Scene.rooms.front().x;
            for (const auto &Room : Scene.rooms)
            {
                if (FMath::Abs(Scene.x - Room.x) < HalfWidth && FMath::Abs(Scene.z - Room.z) < .3f &&
                    Scene.y * Room.y > 0)
                {
                    Place += FString::Printf(TEXT("   ROOM %d"), Room.number);
                    break;
                }
            }
        }
    }
    DrawRect(Panel, 24, 24, 300, 46);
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
        DrawText(TEXT("WASD  Walk     Shift  Run     E  Interact     R  Reset     H  Help     F8  ") + Limit + TEXT(" FPS"),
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

static FTransform ObjectTransform(const campus::Box &Item)
{
    // Metres (right, forward, up) to UE centimetres (forward, right, up).
    const float X = Item.x + (Item.open && Item.kind == 2 ? 1.19f : 0.f);
    const float Y = Item.y + (Item.open && Item.kind == 2 ? (Item.y > 0 ? -.04f : .04f) : 0.f);
    return FTransform(FQuat::Identity, FVector(Y, X, Item.z) * 100, FVector(Item.d, Item.w, Item.h));
}

void ASchoolWalker::BeginPlay()
{
    Super::BeginPlay();
    FString Data;
    const FString Path = FPaths::ProjectContentDir() / (GetWorld()->GetMapName().EndsWith(TEXT("Teaching01"))
                                                            ? TEXT("Generated/teaching_01_ue.scene")
                                                            : TEXT("Generated/teaching_01.scene"));
    if (FFileHelper::LoadFileToString(Data, *Path))
    {
        std::istringstream Buffer(TCHAR_TO_UTF8(*Data));
        bLoaded = Model.load(Buffer);
    }
    if (!bLoaded)
    {
        UE_LOG(LogTemp, Error, TEXT("Run python Tools/generate.py before Play: %s"), *Path);
        return;
    }
    BuildScene();
    UpdateEyes();
    bBenchmark = FParse::Param(FCommandLine::Get(), TEXT("ASchoolBench"));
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
    AActor *Site = GetWorld()->SpawnActor<AActor>();
    Site->SetOwner(this);
    auto *Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    auto *Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    if (!Cube || !Sphere)
    {
        bLoaded = false;
        return;
    }
    TArray<AActor *> Imported;
    UGameplayStatics::GetAllActorsOfClassWithTag(this, AStaticMeshActor::StaticClass(),
                                                 TEXT("ASchoolGenerated"), Imported);
    const bool bDetailed = !Imported.IsEmpty();
    auto Material = [](const TCHAR *Name) {
        return LoadObject<UMaterialInterface>(
            nullptr, *FString::Printf(TEXT("/Game/ASchool/Generated/Materials/M_%s.M_%s"), Name, Name),
            nullptr, LOAD_NoWarn);
    };
    UMaterialInterface *Glass = Material(TEXT("Glass"));
    UMaterialInterface *Door = Material(TEXT("Oak"));
    UMaterialInterface *Knob = Material(TEXT("Brass"));
    UE_LOG(LogTemp, Display, TEXT("ASchool: %d imported sections, %d rooms"), Imported.Num(),
           int32(Model.rooms.size()));

    TMap<FString, UInstancedStaticMeshComponent *> Batches;
    TMap<FString, UMaterialInstanceDynamic *> Palette;
    for (int32 I = 0; I < static_cast<int32>(Model.boxes.size()); ++I)
    {
        const auto &Item = Model.boxes[I];
        if (bDetailed && Item.kind != 2 && Item.kind != 3)
            continue;
        const FString Tint(UTF8_TO_TCHAR(Item.color.c_str()));
        const FString Batch = Tint + (Item.kind == 4 ? TEXT("_sphere") : TEXT("_cube"));
        auto *&Paint = Palette.FindOrAdd(Tint);
        if (!Paint)
        {
            Paint = UMaterialInstanceDynamic::Create(Cube->GetMaterial(0), Site);
            Paint->SetVectorParameterValue(TEXT("Color"), FLinearColor::FromSRGBColor(FColor::FromHex(Tint)));
        }
        if (Item.kind == 2 || Item.kind == 3)
        {
            auto *Leaf = NewObject<UStaticMeshComponent>(Site);
            Leaf->SetStaticMesh(Cube);
            auto *Surface = Item.kind == 3 ? Glass : Door;
            Leaf->SetMaterial(0, Surface ? Surface : Paint);
            Leaf->SetCastShadow(Item.kind != 3);
            Leaf->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Leaf->SetWorldTransform(ObjectTransform(Item));
            Leaf->RegisterComponent();
            if (Item.kind == 2)
            {
                auto *Handle = NewObject<UStaticMeshComponent>(Site);
                Handle->SetStaticMesh(Cube);
                Handle->SetupAttachment(Leaf);
                Handle->SetRelativeLocation(FVector(0, -34.5, -4));
                Handle->SetRelativeScale3D(FVector(2.6, .038, .105));
                Handle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                if (Knob)
                    Handle->SetMaterial(0, Knob);
                Handle->RegisterComponent();
            }
            Moving.Add(I, Leaf);
            continue;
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
        Instances->AddInstance(ObjectTransform(Item), true);
    }
    if (!UGameplayStatics::GetActorOfClass(this, ASchoolDaylight::StaticClass()))
        GetWorld()->SpawnActor<ASchoolDaylight>();
    // Use two wide area lights for each bank of three panels. The atlas handles the ceiling spill.
    const float QuarterWidth = (Model.a + Model.rooms.front().x) * .5f;
    auto AddSource = [this,Site](const FVector& At, FRotator Aim, float Width, float Height, float Radius, bool bWindow)
    {
        auto *Light = NewObject<URectLightComponent>(Site);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetCastShadows(false);
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetIntensity(0.f);
        Light->SetLightColor(bWindow ? FLinearColor(1.f,.95f,.88f) : FLinearColor(1.f,.91f,.79f));
        Light->SetSpecularScale(bWindow ? .12f : .27f);
        Light->SetVolumetricScatteringIntensity(0.f);
        Light->SetSourceWidth(Width);
        Light->SetSourceHeight(Height);
        Light->SetVisibility(false);
        Light->SetAttenuationRadius(Radius);
        Light->SetWorldLocationAndRotation(At,Aim);
        Light->RegisterComponent();
        Lamps.Add(Light);
    };
    // A broad, inward-facing source approximates indirect daylight from the row of panes.
    for (const auto& Room : Model.rooms)
    {
        const float Side = FMath::Sign(Room.y);
        const FVector At(Side*(Model.b-.21f)*100, Room.x*100, (Room.z+1.9f)*100);
        AddSource(At,FRotator(-9, Side > 0 ? 180 : 0, 0), QuarterWidth*285, 155.f, 680.f, true);
    }
    TSet<FIntVector> Fixtures;
    for (const auto &Item : Model.boxes)
    {
        if (Item.material != 7 || Item.w < 1.f)
            continue;
        const bool bHall = FMath::Abs(Item.y) < Model.c;
        float X = Item.x;
        if (!bHall)
        {
            // Measure inward from either facade. Fixture centres are at 1, 2 and 3 quarter widths.
            const float Slot = FMath::Fmod(Model.a - FMath::Abs(X), 4.f*QuarterWidth);
            if (FMath::IsNearlyEqual(Slot, 2.f*QuarterWidth, .005f))
                continue;
            X += FMath::Sign(X) * (Slot < 2.f*QuarterWidth ? -.12f : .12f) * QuarterWidth;
        }
        const FVector At = FVector(Item.y, X, Item.z - Item.h * .5f - .04f) * 100;
        const FIntVector Key(At);
        if (Fixtures.Contains(Key))
            continue;
        Fixtures.Add(Key);
        AddSource(At,FRotator(-90,0,0), bHall ? Item.w*100.f : QuarterWidth*123.f,
                  Item.d*100.f, bHall ? 575.f : 475.f, false);
    }
    UE_LOG(LogTemp, Display, TEXT("ASchool: %d local lights"), Lamps.Num());
    RefreshLights();
}

void ASchoolWalker::RefreshLights()
{
    const FVector Eye(Model.y * 100, Model.x * 100, Model.eye * 100);
    if (FVector::DistSquared(Eye, LastLightEye) < 1.0)
        return;
    LastLightEye = Eye;
    for (auto &Light : Lamps)
    {
        const FVector At = Light->GetComponentLocation();
        const FVector Offset = At - Eye;
        const bool bHall = FMath::Abs(At.X) < Model.c * 100.f;
        const bool bWindow = FMath::Abs(At.X) > (Model.b-.5f) * 100.f;
        // Fade about the eye height on each storey, not the fixture height.
        const float Dz = FMath::Abs(float(Offset.Z) - (bWindow ? 28.f : (Model.height - 1.98f)*100.f));
        float Gain = 1.f - FMath::SmoothStep(Model.height * 34.f, Model.height * 79.f, Dz);
        if (!bHall && Gain > 0.f)
            Gain *= 1.f - FMath::SmoothStep(920.f, 1650.f, float(Offset.Size2D()));
        const float Power = Gain * (bWindow ? 7.8f : bHall ? 10.4f : 8.3f);
        const bool bActive = Power > .01f;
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
void ASchoolWalker::TickPreview()
{
    if (FScreenshotRequest::IsScreenshotRequested())
        return;
    if (PreviewFrame == 0 || PreviewFrame == 100)
    {
        const bool bInside = PreviewFrame == 100;
        FVector Target(0, 0, Model.height * Model.floors * .44f);
        Model.x = -.86f;
        Model.y = -Model.b - 32.f;
        Model.eye = 2.16f;
        if (bInside)
        {
            const auto* Room = &Model.rooms.front();
            for (const auto& Candidate : Model.rooms)
                if (Candidate.z == 0 && Candidate.y < 0 && Candidate.x < 0 && Candidate.x > Room->x)
                    Room = &Candidate;
            const float Width = (Model.a + Model.rooms.front().x) * 2.f;
            Model.x = Room->x + Width * .5f - .55f;
            Model.y = -Model.b + .53f;
            Model.eye = 1.65f;
            Target = FVector(-Model.c, Room->x - Width * .08f, 1.33);
        }
        const FRotator View = (Target - FVector(Model.y, Model.x, Model.eye)).Rotation();
        Model.yaw = float(FMath::DegreesToRadians(View.Yaw));
        Model.pitch = float(FMath::DegreesToRadians(View.Pitch));
        Eyes->FieldOfView = bInside ? 81.2f : 76.1f;
        UpdateEyes();
        RefreshLights();
    }
    if (PreviewFrame == 90 || PreviewFrame == 190)
    {
        const FString Name = PreviewFrame == 90 ? TEXT("UE_Exterior.png") : TEXT("UE_Room.png");
        const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Preview") / Name);
        FScreenshotRequest::RequestScreenshot(Path, false, false, false);
    }
    if (++PreviewFrame == 200)
        FPlatformMisc::RequestExit(false);
}

// Repeatable indoor route. Capture static frames separately from the timed movement.
void ASchoolWalker::TickBenchmark()
{
    if (FScreenshotRequest::IsScreenshotRequested())
        return;
    constexpr int32 FramesPerView = 640;
    const bool bHall = PreviewFrame >= FramesPerView;
    const int32 Frame = PreviewFrame % FramesPerView;
    const TCHAR* View = bHall ? TEXT("Hall") : TEXT("Class");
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
    UpdateEyes();
    RefreshLights();
    if (Frame >= 180 && Frame <= 240 && Frame % 20 == 0)
    {
        const FString Name = FString::Printf(TEXT("Bench_%s_%d.png"), View, Frame);
        FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(
            FPaths::ProjectDir() / TEXT("Preview") / Name), false, false, false);
    }
    if (++PreviewFrame == FramesPerView * 2)
        FPlatformMisc::RequestExit(false);
}

void ASchoolWalker::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    auto *PC = Cast<APlayerController>(GetController());
    if (!bLoaded || !PC)
        return;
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
    Model.yaw += DX * .0022f;
    Model.pitch = FMath::Clamp(Model.pitch + DY * .0022f, -1.44f, 1.44f);
    if (PC->WasInputKeyJustPressed(EKeys::R))
        Model.reset();
    if (PC->WasInputKeyJustPressed(EKeys::H))
        bHelp = !bHelp;
    if (PC->WasInputKeyJustPressed(EKeys::F8) && GetWorld()->WorldType == EWorldType::Game)
    {
        MaxFPS = MaxFPS == 60 ? 90 : (MaxFPS == 90 ? 0 : 60);
        GEngine->SetMaxFPS(MaxFPS);
    }
    const float DT = FMath::Min(DeltaTime, .08f);
    Model.walk(PC->IsInputKeyDown(EKeys::W) - PC->IsInputKeyDown(EKeys::S),
               PC->IsInputKeyDown(EKeys::D) - PC->IsInputKeyDown(EKeys::A),
               DT * (PC->IsInputKeyDown(EKeys::LeftShift) ? 5.f : 2.7f), DT);
    RefreshLights();
    if (PC->WasInputKeyJustPressed(EKeys::E))
    {
        const int32 Id = Model.target();
        if (!Model.toggle(Id))
        {
            UpdateEyes();
            return;
        }
        const auto &Item = Model.boxes[Id];
        auto *Leaf = Moving.FindChecked(Id).Get();
        Leaf->SetWorldTransform(ObjectTransform(Item));
        Leaf->SetVisibility(!(Item.kind == 3 && Item.open));
    }
    UpdateEyes();
}
