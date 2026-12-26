@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -File Tools\Buildings\dorm.ps1 -Action Check
set "result=%errorlevel%"
pause
exit /b %result%
