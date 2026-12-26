#include "DormMode.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"

void ADormWalker::ReadSlides()
{
    for (TActorIterator<ADormBatch> It(GetWorld()); It; ++It)
    {
        ADormBatch& Batch=**It;
        if (Batch.Controls.IsEmpty()) continue;
        auto* Instances=CastChecked<UInstancedStaticMeshComponent>(Batch.GetRootComponent());
        const bool Sensor=Batch.Travel.IsEmpty();
        if (!ensure(Batch.Controls.Num()==Instances->GetInstanceCount() &&
                    (Sensor || Batch.Travel.Num()==Batch.Controls.Num()))) continue;
        if (Sensor)
        {
            Instances->SetHiddenInGame(true);
            Instances->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
            Instances->SetCollisionResponseToAllChannels(ECR_Ignore);
            Instances->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
            // ISM physics bodies copy the collision filter during registration.
            // Rebuild only the target batches once, never while sliding.
            Instances->RecreatePhysicsState();
        }
        for (int32 i=0;i<Batch.Controls.Num();++i)
        {
            FSlide& Slide=Slides.FindOrAdd(Batch.Controls[i]);
            FTransform At;
            Instances->GetInstanceTransform(i,At,Sensor);
            if (Sensor)
            {
                Slide.Kind=Batch.Kind;
                Slide.Opening=At;
            }
            else Slide.Parts.Add(FPiece{Instances,i,At,Batch.Travel[i]});
        }
    }
    UE_LOG(LogTemp,Display,TEXT("Y19 controls %d"),Slides.Num());
}

int32 ADormWalker::LookAtSlide() const
{
    FHitResult Hit;
    const FVector Eye=GetActorLocation()+FVector(0,0,76);
    if (GetWorld()->LineTraceSingleByChannel(Hit,Eye,Eye+View.Vector()*240,ECC_Visibility,
        FCollisionQueryParams(SCENE_QUERY_STAT(DormUse),false,this)))
    {
        const auto* Batch=Cast<ADormBatch>(Hit.GetActor());
        if (Batch && Batch->Controls.IsValidIndex(Hit.Item)) return Batch->Controls[Hit.Item];
    }
    return INDEX_NONE;
}

bool ADormWalker::Occupied(const FSlide& Slide) const
{
    const FVector Dist=Slide.Opening.InverseTransformPositionNoScale(GetActorLocation()).GetAbs();
    const FVector Half=Slide.Opening.GetScale3D()*50;
    const auto* Capsule=GetCapsuleComponent();
    const double Radius=Capsule->GetScaledCapsuleRadius()+3;
    return Dist.X<Half.X+Radius && Dist.Y<Half.Y+Radius &&
           Dist.Z<Half.Z+Capsule->GetScaledCapsuleHalfHeight();
}

FString ADormWalker::Hint() const
{
    const auto* Slide=Slides.Find(Focus);
    if (!Slide) return FString();
    if (Slide->bOpening && Occupied(*Slide)) return TEXT("Step clear to close");
    return FString::Printf(TEXT("[E]  %s %s"),Slide->bOpening?TEXT("Close"):TEXT("Open"),*Slide->Kind);
}

bool ADormWalker::UseSlide(int32 Id)
{
    auto* Slide=Slides.Find(Id);
    if (!Slide || Slide->Parts.IsEmpty() || (Slide->bOpening && Occupied(*Slide))) return false;
    Slide->bOpening=!Slide->bOpening;
    Moving.AddUnique(Id);
    return true;
}

void ADormWalker::UpdateSlides(float Seconds)
{
    for (int32 i=Moving.Num()-1;i>=0;--i)
    {
        FSlide& Slide=Slides.FindChecked(Moving[i]);
        if (!Slide.bOpening && Occupied(Slide)) Slide.bOpening=true;
        Slide.Progress=FMath::Clamp(Slide.Progress+Seconds*(Slide.bOpening?2.6f:-2.6f),0.f,1.f);
        const float Fraction=FMath::SmoothStep(0.f,1.f,Slide.Progress);
        for (const auto& Piece:Slide.Parts)
        {
            if (!Piece.Mesh.IsValid()) continue;
            FTransform At=Piece.Closed;
            At.AddToTranslation(FVector(0,Piece.Distance*Fraction,0));
            Piece.Mesh->UpdateInstanceTransform(Piece.Index,At,false,true,true);
        }
        if (Slide.Progress==0 || Slide.Progress==1) Moving.RemoveAtSwap(i);
    }
}
