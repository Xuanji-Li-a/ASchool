using UnrealBuildTool;

public class ASchoolTarget : TargetRules
{
    public ASchoolTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        ExtraModuleNames.Add("ASchool");
    }
}
