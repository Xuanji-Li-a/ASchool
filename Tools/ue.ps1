[CmdletBinding()]
param(
    [ValidateSet("Check","Plan","Campus","CampusArt","CampusImport","Art","Import","Editor","Play","Build","Verify","Capture","Bench","Package","Jiading","Walk","WhiteBench","WhiteEditor")]
    [string]$Action = "Check",
    [string]$Engine = $env:ASCHOOL_UE,
    [string]$Blender = $env:ASCHOOL_BLENDER
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
if (!$Engine) {
    $Engine = 'F:\Epic Games\UE_5.6'
    foreach ($p in @($Engine,"$env:ProgramFiles\Epic Games\UE_5.6",'F:\UE_5.6','F:\UnrealEngine\UE_5.6','F:\Epic\UE_5.6')) {
        if (Test-Path "$p\Engine\Binaries\Win64\UnrealEditor.exe") {$Engine=$p; break}
    }
}
if (!$Blender) {
    $Blender = (Get-ChildItem -Path 'F:\Blender\blender-4.5.*-windows-x64\blender.exe' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
}
$editor = "$Engine\Engine\Binaries\Win64\UnrealEditor.exe"
$cmdEditor = "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$build = "$Engine\Engine\Build\BatchFiles\Build.bat"
$project = "$root\ASchool.uproject"
$scene = "$root\Content\Generated\teaching_01.scene"
$map = '/Game/ASchool/Campus/Campus'
$mapFile = "$root\Content\ASchool\Campus\Campus.umap"
$report = "$root\Saved\ASchoolImport.json"
$env:BLENDER_USER_RESOURCES = "$root\Build\BlenderUser"
[Environment]::SetEnvironmentVariable('UE-ZenDataPath',"$root\DerivedDataCache\Zen",'Process')
[Environment]::SetEnvironmentVariable('UE-LocalDataCachePath',"$root\DerivedDataCache\Local",'Process')
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = if (Test-Path $vswhere) { & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath }
function Invoke-SchoolTool {
    param([string]$Tool, [string[]]$Arguments)
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed ($LASTEXITCODE)" }
}

if ($Action -eq 'Check') {
    Write-Host "Python: $((Get-Command python).Source)"
    Write-Host "Visual Studio C++: $vs"
    $sdk = Get-ChildItem 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Microsoft SDKs\NETFXSDK' -ErrorAction SilentlyContinue |
        ForEach-Object { $_.GetValue('KitsInstallationFolder') } |
        Where-Object { $_ -and (Test-Path (Join-Path $_ 'Include\um\mscoree.h')) } | Select-Object -Last 1
    if ($sdk) { Write-Host ".NET Framework SDK: $sdk" }
    else { Write-Warning 'Check .NET Framework SDK in Visual Studio Installer (UE SwarmInterface).' }
    Write-Host "Blender: $Blender"
    Write-Host "Unreal Editor: $editor   installed=$(Test-Path $editor)"
    Write-Host "Generated map: $(Test-Path $mapFile)"
    Write-Host "Scene: $(Test-Path $scene)"
    Write-Host "F: free space $([math]::Round((Get-PSDrive F).Free / 1GB)) GB"
    return
}
if ($Action -in @('Campus','CampusArt')) {
    Invoke-SchoolTool python @('Tools/campus.py')
    Invoke-SchoolTool python @('Tools/surfaces.py','--residence')
    Invoke-SchoolTool $Blender @('-b','--factory-startup','--python-exit-code','1','--python','Tools/campus_blender.py','--','--residence')
    if ($Action -eq 'CampusArt') {return}
}
if ($Action -in @('Plan','Art')) {
    Invoke-SchoolTool python @('Tools/floorplan.py')
    if ($Action -eq 'Plan') {return}
    if (!$Blender -or !(Test-Path $Blender)) {throw 'No Blender 4.5. Set ASCHOOL_BLENDER to blender.exe.'}
    New-Item -ItemType Directory -Force -Path $env:BLENDER_USER_RESOURCES,"$root\Preview" | Out-Null
    Invoke-SchoolTool python @('Tools/generate.py')
    Invoke-SchoolTool python @('Tools/surfaces.py')
    Invoke-SchoolTool $Blender @('-b','--factory-startup','--python-exit-code','1','--python','Tools/campus_blender.py','--','--render-campus')
    Invoke-SchoolTool $Blender @('-b','--factory-startup','--python-exit-code','1','--python','Tools/check_art.py')
    return
}
if (!(Test-Path $editor) -or !(Test-Path $build)) {throw "UE 5.6 missing at $Engine. Set ASCHOOL_UE to the UE_5.6 folder."}
if (!$vs) {throw 'Visual Studio x64 C++ tools not found'}
if ($Action -in @('Jiading','Walk','WhiteBench','WhiteEditor')) {
    $map='/Game/ASchool/Jiading/Whitebox'
    if ($Action -eq 'Jiading') {
        if (!$Blender) {throw 'Set ASCHOOL_BLENDER to blender.exe'}
        Invoke-SchoolTool python @('Tools/whitebox.py')
        Invoke-SchoolTool $Blender @('-b','--factory-startup','--python-exit-code','1','--python','Tools/whitebox_blender.py')
        Invoke-SchoolTool $build @('ASchoolEditor','Win64','Development',"-Project=$project",'-WaitMutex','-MaxParallelActions=3')
        $stamp=Get-Date
        Invoke-SchoolTool $cmdEditor @($project,'/Engine/Maps/Entry',"-ExecutePythonScript=$root\Tools\import_whitebox.py",'-unattended','-NoSound','-NoSplash','-NoLiveCoding','-stdout','-FullStdOutLogOutput')
        if (!(Test-Path Saved/Whitebox.json) -or (Get-Item Saved/Whitebox.json).LastWriteTime -lt $stamp) {throw 'Whitebox not saved'}
        Get-Content Saved/Whitebox.json
        return
    }
    if (!(Test-Path Content/ASchool/Jiading/Whitebox.umap) -or !(Test-Path Content/Generated/jiading.scene)) {throw 'Run UE5.bat Jiading first'}
    if ($Action -eq 'WhiteEditor') { & $editor $project $map; return }
    if ($Action -eq 'Walk') { & $editor $project $map -game -windowed -ResX=1600 -ResY=900 -NoSplash; return }
    $log="$root\Saved\Logs\WhiteBench.log"
    New-Item -ItemType Directory -Force -Path "$root\Preview" | Out-Null
    Invoke-SchoolTool $cmdEditor @($project,$map,'-game','-RenderOffscreen','-JiadingBench','-ResX=1600','-ResY=900','-ForceRes','-windowed','-NoSound','-NoSplash','-unattended','-NoVSync','-ExecCmds=quitafter 90',"-abslog=$log")
    $stats=Select-String -Path $log -Pattern 'JiadingBench site'
    if ($stats.Count -ne 4) {throw 'Incomplete whitebox benchmark'}
    $stats | ForEach-Object {Write-Host $_.Line}
    return
}
if ($Action -in @('Import','Campus','CampusImport','Build','Package')) {
    if (!(Test-Path $scene)) {Invoke-SchoolTool python @('Tools/generate.py')}
    if (!(Test-Path "$root\ASchool.sln")) {
        Invoke-SchoolTool $build @('-ProjectFiles',"-Project=$project",'-Game','-Engine','-Progress')
    }
    Invoke-SchoolTool $build @('ASchoolEditor','Win64','Development',"-Project=$project",'-WaitMutex','-MaxParallelActions=3')
    if ($Action -eq 'Build') {return}
    if ($Action -in @('Campus','CampusImport')) {
        $stamp = Get-Date
        $report = "$root\Saved\ASchoolCampus.json"
        Invoke-SchoolTool $cmdEditor @($project,'/Engine/Maps/Entry',"-ExecutePythonScript=$root\Tools\import_campus.py",'-unattended','-NoSound','-NoSplash','-NoLiveCoding','-stdout','-FullStdOutLogOutput')
        if (!(Test-Path $mapFile) -or !(Test-Path $report) -or (Get-Item $report).LastWriteTime -lt $stamp) {
            throw 'Campus import not confirmed. See Saved\Logs\ASchool.log'
        }
        Get-Content $report
        return
    }
    if ($Action -eq 'Package') {
        Invoke-SchoolTool python @('Tools/campus.py','--check')
        if (!(Test-Path $mapFile) -or !(Test-Path 'Content\Generated\campus_ue.scene') -or
            !(Select-String -Path 'Config\DefaultEngine.ini' -SimpleMatch "GameDefaultMap=$map")) {
            throw 'Run Campus before packaging.'
        }
        $archive = "$root\Build\UE-Win64-v0.5.3"
        Invoke-SchoolTool "$Engine\Engine\Build\BatchFiles\RunUAT.bat" @(
            'BuildCookRun',"-project=$project",'-noP4','-utf8output','-unattended',
            '-platform=Win64','-clientconfig=Development','-build','-cook',"-map=$map+/Game/ASchool/Campus/TeachingDetail+/Game/ASchool/Campus/DormDetail",
            '-stage','-pak','-archive',"-archivedirectory=$archive",'-prereqs',
            '-ubtargs=-MaxParallelActions=3')
        if (!(Test-Path "$archive\Windows\ASchool.exe")) {throw 'No packaged ASchool.exe found'}
        Write-Host "$archive\Windows\ASchool.exe"
        return
    }
    $stamp = Get-Date
    $mapFile = "$root\Content\ASchool\Generated\Teaching01.umap"
    if (!(Test-Path "$root\Art\Campus.fbx")) {throw 'No FBX. Run the Art action.'}
    if ((Get-Item 'Data\teaching_01.json').LastWriteTime -gt (Get-Item 'Art\Campus.fbx').LastWriteTime -or
        (Get-Item 'Data\teaching_01.json').LastWriteTime -gt (Get-Item $scene).LastWriteTime) {
        throw 'Configuration changed. Run Art before Import to synchronize meshes and collision.'
    }
    Invoke-SchoolTool $cmdEditor @($project,"-ExecutePythonScript=$root\Tools\import_ue.py",'-unattended','-NoSound','-NoSplash','-NoLiveCoding','-stdout','-FullStdOutLogOutput')
    if (!(Test-Path $mapFile) -or !(Test-Path $report) -or (Get-Item $report).LastWriteTime -lt $stamp) {
        throw 'Import not confirmed. See Saved\Logs\ASchool.log'
    }
    foreach ($file in @('DefaultEngine.ini','DefaultGame.ini')) {
        $settings = "$root\Config\$file"
        $content = [IO.File]::ReadAllText($settings).Replace('/Engine/Maps/Entry',$map)
        [IO.File]::WriteAllText($settings,$content,[Text.UTF8Encoding]::new($false))
    }
    Get-Content $report
    return
}
if (!(Test-Path $mapFile)) { throw 'No generated level. Run the Campus action first.' }
$hasRivers = Select-String -Path 'Content\Generated\campus_ue.scene' -Pattern '^CAMPUS[345] .* [1-8]$' -Quiet
$hasDorm = Select-String -Path 'Content\Generated\campus_ue.scene' -Pattern '^\S+ dorm ' -Quiet
if ($Action -eq 'Verify') {
    Invoke-SchoolTool python @('Tools/campus.py','--check')
    $log="$root\Saved\Logs\ASchoolSmoke.log"
    Invoke-SchoolTool $cmdEditor @($project,$map,'-game','-nullrhi','-NoSound','-NoSplash','-unattended','-ExecCmds=quit',"-abslog=$log")
    if (!(Select-String -Path $log -Pattern "ASchool: [1-9][0-9]* imported sections, [0-9]+ rooms")) {throw 'Map/game startup not confirmed'}
} elseif ($Action -eq 'Bench') {
    New-Item -ItemType Directory -Force -Path "$root\Preview" | Out-Null
    $log="$root\Saved\Logs\ASchoolBench.log"
    Invoke-SchoolTool $cmdEditor @($project,$map,'-game','-RenderOffscreen','-ASchoolBench','-ResX=1600','-ResY=900','-ForceRes','-windowed','-NoSound','-NoSplash','-unattended','-NoVSync',"-abslog=$log")
    $stats = Select-String -Path $log -Pattern 'ASchoolBench (Hall|Class|Campus|Dorm|West|East|Street|Avenue):'
    $extra = [int][bool]($stats | Where-Object { $_.Line -match 'ASchoolBench Street:' })
    if ($stats.Count -ne ($extra+4+[int][bool]$hasDorm+2*[int]($hasDorm -and $hasRivers))) {throw 'Incomplete benchmark'}
    $stats | ForEach-Object {Write-Host $_.Line}
} elseif ($Action -eq 'Capture') {
    New-Item -ItemType Directory -Force -Path "$root\Preview" | Out-Null
    $stamp = Get-Date
    Invoke-SchoolTool $cmdEditor @($project,$map,'-game','-RenderOffscreen','-ASchoolPreview','-ResX=1440','-ResY=810','-ForceRes','-windowed','-NoSound','-NoSplash','-unattended',"-abslog=$root\Saved\Logs\ASchoolPreview.log")
    $views = @('Exterior','Room','Campus')
    if ($hasDorm) { $views += @('Dorm','DormRoom','District','Far','Blend','Near') }
    if ($hasDorm -and $hasRivers) { $views += @('WestRiver','EastRiver','RiverBridge') }
    if ($hasDorm -and $hasRivers -and (Select-String -Path 'Content\Generated\campus_ue.scene' -Pattern '^[a-f0-9]{64} [1-9][0-9]* [0-9]+$' -Quiet)) {
        $views += @('Streets','WestHall')
        if (Select-String -Path 'Content\Generated\campus_ue.scene' -Pattern ' streetlight$' -Quiet) {
            $views += @('Parking','Plaza','Boulevard')
        }
    }
    if ((Get-Content 'Content\Generated\teaching_01_ue.scene' -TotalCount 1) -like 'AS2 *') { $views += 'Passage' }
    foreach ($view in $views) {
        $shot = Get-Item "$root\Preview\UE_$view.png"
        if ($shot.LastWriteTime -lt $stamp -or $shot.Length -lt 1024) {throw "Missing or stale UE screenshot: $view"}
        Write-Host $shot.FullName
    }
} elseif ($Action -eq 'Play') {
    & $editor $project $map -game -windowed -ResX=1600 -ResY=900
} else {
    & $editor $project $map
}
