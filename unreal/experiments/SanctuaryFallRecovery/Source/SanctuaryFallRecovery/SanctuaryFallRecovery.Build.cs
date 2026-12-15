using UnrealBuildTool;

public class SanctuaryFallRecovery : ModuleRules
{
    public SanctuaryFallRecovery(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
    }
}
