#include "DormMode.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "EngineUtils.h"

const TCHAR* ADormWalker::QualityLabel() const
{
    return Quality==0 ? TEXT("Low") : Quality==1 ? TEXT("Balanced") : TEXT("High");
}

void ADormWalker::ApplyQuality(int32 Preset)
{
    Quality=FMath::Clamp(Preset,0,2);
    PreviousLightEye.Z=-1.e8;
    // Per-view settings only. Leave the campus and editor scalability untouched.
    auto& Post=FindComponentByClass<UCameraComponent>()->PostProcessSettings;
    Post.bOverride_AmbientOcclusionIntensity=true;
    Post.bOverride_AmbientOcclusionQuality=true;
    Post.bOverride_ScreenSpaceReflectionIntensity=true;
    Post.AmbientOcclusionIntensity=Quality==0 ? .55f : .82f;
    Post.AmbientOcclusionQuality=Quality==0 ? 20.f : Quality==1 ? 50.f : 80.f;
    Post.ScreenSpaceReflectionIntensity=Quality==0 ? 0.f : Quality==1 ? 40.f : 70.f;
    UE_LOG(LogTemp,Display,TEXT("Y19 quality %s"),QualityLabel());
}

void ADormWalker::ReadCeilingLights()
{
    for (TActorIterator<ADormBatch> It(GetWorld()); It; ++It)
    {
        if (It->Kind!=TEXT("Ceiling")) continue;
        const auto* Fixtures=CastChecked<UInstancedStaticMeshComponent>(It->GetRootComponent());
        for (int32 i=0;i<Fixtures->GetInstanceCount();++i)
        {
            FTransform At;
            Fixtures->GetInstanceTransform(i,At,true);
            CeilingLights.Add(At.GetLocation()-FVector(0,0,9));
        }
    }
}

// Use the saved panel positions, including those over the hall and washrooms.
// A smooth cutoff at the first unallocated fixture keeps the nearest lights stable.
void ADormWalker::RefreshLights()
{
    const FVector Eye=GetActorLocation()+FVector(0,0,76);
    if (FVector::DistSquared(Eye,PreviousLightEye)<4.) return;
    PreviousLightEye=Eye;
    const int32 Limit=6+3*Quality;
    constexpr double Range=850.;
    struct FNearby { int32 Index; double Distance, Vertical; };
    TArray<FNearby,TInlineAllocator<40>> Nearby;
    if (bUseLights)
    {
        for (int32 i=0;i<CeilingLights.Num();++i)
        {
            const FVector Offset=CeilingLights[i]-Eye;
            if (Offset.Z < -40. || Offset.Z>315. || Offset.SizeSquared2D()>=Range*Range) continue;
            const double Vertical=FMath::SmoothStep(-40.,45.,Offset.Z)*(1.-FMath::SmoothStep(255.,315.,Offset.Z));
            Nearby.Add({i,Offset.Size2D(),Vertical});
        }
    }
    Nearby.Sort([](const FNearby& A,const FNearby& B){return A.Distance<B.Distance;});
    const int32 Count=FMath::Min(Limit,Nearby.Num());
    const double Edge=Nearby.Num()>Limit ? Nearby[Limit].Distance : Range;
    for (int32 i=0;i<Count;++i)
    {
        if (i==LocalLights.Num())
        {
            auto* Spot=NewObject<USpotLightComponent>(this);
            Spot->SetMobility(EComponentMobility::Movable);
            Spot->SetCastShadows(false);
            Spot->SetIntensityUnits(ELightUnits::Candelas);
            Spot->SetAttenuationRadius(375.f);
            Spot->SetInnerConeAngle(25.f);
            Spot->SetOuterConeAngle(48.f);
            Spot->SetSourceRadius(13.f);
            Spot->SetLightColor(FLinearColor(1.f,.91f,.80f));
            Spot->SetSpecularScale(.22f);
            Spot->SetVolumetricScatteringIntensity(0.f);
            Spot->SetWorldRotation(FRotator(-90.,0.,0.));
            Spot->RegisterComponent();
            LocalLights.Add(Spot);
        }
        auto* Spot=LocalLights[i].Get();
        const FNearby& Point=Nearby[i];
        const double Fade=1.-FMath::SmoothStep(Edge*.60,Edge,Point.Distance);
        Spot->SetWorldLocation(CeilingLights[Point.Index]);
        Spot->SetIntensity(9.f*Point.Vertical*Fade);
        Spot->SetVisibility(true);
    }
    for (int32 i=Count;i<LocalLights.Num();++i) LocalLights[i]->SetVisibility(false);
}
