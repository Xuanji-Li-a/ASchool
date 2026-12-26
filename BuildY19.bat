@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -File Tools\Buildings\dorm.ps1 -Action Build
set "result=%errorlevel%"
if not "%result%"=="0" pause
exit /b %result%
