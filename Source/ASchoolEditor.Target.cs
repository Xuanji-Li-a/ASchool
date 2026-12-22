using UnrealBuildTool;

public class ASchoolEditorTarget : TargetRules
{
    public ASchoolEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        ExtraModuleNames.Add("ASchool");
    }
}
