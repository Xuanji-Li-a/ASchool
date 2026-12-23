@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="" (
    powershell.exe -NoProfile -File Tools\ue.ps1 -Action Check
    echo.
    echo Options: UE5.bat Plan / Art / Build / Import / Campus / Verify / Capture / Bench / Editor / Play / Package
    pause
    exit /b 0
)
powershell.exe -NoProfile -File Tools\ue.ps1 -Action "%~1"
exit /b %errorlevel%
