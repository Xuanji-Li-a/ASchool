param([ValidateSet("Build","Play","Check","Import")][string]$Action="Build")
$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location -LiteralPath $root
$engine = $env:ASCHOOL_UE
if (!$engine) { $engine = 'F:\Epic Games\UE_5.6' }
$project = "$root\ASchool.uproject"
$map = '/Game/ASchool/Buildings/Y19/Y19'
$editor = "$engine\Engine\Binaries\Win64\UnrealEditor.exe"
$cmdEditor = "$engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
[Environment]::SetEnvironmentVariable('UE-ZenDataPath',"$root\DerivedDataCache\Zen",'Process')
[Environment]::SetEnvironmentVariable('UE-LocalDataCachePath',"$root\DerivedDataCache\Local",'Process')
if (!(Test-Path $editor)) { throw "UE 5.6 missing. Set ASCHOOL_UE to your engine folder." }

if ($Action -in @("Build","Import")) {
    & python Tools/Buildings/generator.py
    if ($LASTEXITCODE) { throw "Invalid Y19 layout" }
    & python -m Tools.SurfaceLibrary.surface_maps
    if ($LASTEXITCODE) { throw "PBR generation failed. Check numpy and Pillow." }
    if ($Action -eq "Build") {
        & "$engine\Engine\Build\BatchFiles\Build.bat" ASchoolEditor Win64 Development "-Project=$project" -WaitMutex -MaxParallelActions=3
        if ($LASTEXITCODE) { throw "Editor build failed" }
    }
    $stamp=Get-Date
    & $cmdEditor $project /Engine/Maps/Entry "-ExecutePythonScript=$root\Tools\Buildings\import_dorm.py" -unattended -NoSound -NoSplash -NoLiveCoding -stdout -FullStdOutLogOutput "-abslog=$root\Saved\Logs\Y19Import.log"
    if ($LASTEXITCODE -or !(Test-Path Saved/Y19.json) -or (Get-Item Saved/Y19.json).LastWriteTime -lt $stamp) {
        throw "Import failed. Check Saved/Logs/Y19Import.log"
    }
    Get-Content Saved/Y19.json
    return
}
if (!(Test-Path Content/ASchool/Buildings/Y19/Y19.umap)) { throw "Run BuildY19.bat first." }
if ($Action -eq "Play") {
    & $editor $project $map -game -windowed -ResX=1920 -ResY=1080 -NoSplash
    return
}
if (!(Test-Path Build/Y19/route.txt) -or !(Test-Path Saved/Y19.json)) { throw "Run BuildY19.bat before checking." }
$report = Get-Content -Raw Saved/Y19.json | ConvertFrom-Json
$plan = Get-Content -Raw Build/Y19/plan.json | ConvertFrom-Json
if ($plan.revision -ne $report.revision) { throw "Plan and exported level differ. Rebuild Y19." }
New-Item -ItemType Directory -Force -Path "$root\Preview\Y19" | Out-Null
$log="$root\Saved\Logs\Y19Check.log"
$panels = @($plan.boxes | Where-Object { $_[0] -eq 'Panel' }).Count
& $cmdEditor $project $map -game -RenderOffscreen -DormCheck -ResX=1920 -ResY=1080 -ForceRes -windowed -NoSound -NoSplash -unattended -NoVSync -Seconds=240 "-abslog=$log"
if ($LASTEXITCODE -or !(Select-String -Path $log -Pattern "Y19 walked $($report.route) points") -or
    !$panels -or !(Select-String -Path $log -Pattern "Y19 lighting $panels anchors, pool peak ([1-9]|1[0-2])\b") -or
    !(Select-String -Path $log -Pattern "Y19 controls $($report.controls)") -or
    !(Select-String -Path $log -Pattern 'Y19 doorway protected') -or
    @(Select-String -Path $log -Pattern 'Y19 interaction (Open|Close)').Count -ne $report.interactions -or
    (Select-String -Path $log -Pattern '(Y19[/\\]Materials|Shared[/\\]Surfaces).*?(missing bUsedWithInstancedStaticMeshes|Failed to compile Material)|Failed to compile Material.*?(Y19|Shared[/\\]Surfaces)')) { throw "Walk or material check failed. Check $log" }
Select-String -Path $log -Pattern 'Y19 (sample|walked|interaction|lighting)' | ForEach-Object { Write-Host $_.Line }
