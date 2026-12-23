[CmdletBinding()]
param([ValidateRange(1,5)][int]$Rounds=1)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$game="$root\Build\UE-Win64-v0.5.3\Windows"
$logs="$root\Build\Logs\Campus053"
if (!(Test-Path "$game\ASchool.exe")) {throw 'Run UE5.bat Package first.'}
New-Item -ItemType Directory -Force $logs,"$game\ASchool\Preview" | Out-Null
function Invoke-CampusRun {
    param([string]$Name,[string[]]$Flags)
    $log="$logs\$Name.log"
    $options=$Flags+@('-RenderOffscreen','-NoSound','-NoSplash','-unattended',
        '-NoVSync','-windowed','-ForceRes','-ResX=1600','-ResY=900',"-abslog=""$log""")
    $stamp=Get-Date
    $proc=Start-Process -FilePath "$game\ASchool.exe" -WorkingDirectory $game -ArgumentList $options -WindowStyle Hidden -Wait -PassThru
    if ($proc.ExitCode -or !(Test-Path $log) -or (Get-Item $log).LastWriteTime -lt $stamp) {
        throw "Launch failed: $Name ($($proc.ExitCode))"
    }
    if (Select-String -Path $log -Pattern 'Fatal error|: Error:|missing bUsedWithInstancedStaticMeshes|Failed to load package') {
        throw "See $log for runtime errors"
    }
    if ($Name -eq 'Reload') {
        if (!(Select-String -Path $log -SimpleMatch 'ASchoolStreamTest PASS')) {throw "Reload test failed: $log"}
        Write-Host 'PASS: unload and reload, door/window restoration'
        return
    }
    $stats=Select-String -Path $log -Pattern 'ASchoolBench (Class|Hall|Campus|Dorm|West|East|Street|Avenue):|ASchoolStream all='
    if ($stats.Count -lt 5 -or !($stats[-1].Line -match 'errors=0 ')) {throw "Incomplete measurements: $log"}
    foreach ($match in $stats) {
        $line=$match.Line -replace '^.*Display: ',''
        Write-Host "$Name $line"
        Add-Content -LiteralPath "$logs\results.txt" -Value "$Name $line"
    }
}
Invoke-CampusRun 'Reload' @('-ASchoolStreamTest')
Set-Content -LiteralPath "$logs\results.txt" -Value "Win64 1600x900 $(Get-Date -Format s)"
for ($i=1;$i -le $Rounds;$i++) {
    # Reverse the order between pairs to reduce warm-cache and power bias.
    if ($i%2) {Invoke-CampusRun "Stream$i" @('-ASchoolBench')}
    Invoke-CampusRun "All$i" @('-ASchoolBench','-ASchoolAll')
    if (!($i%2)) {Invoke-CampusRun "Stream$i" @('-ASchoolBench')}
}
