@echo off
setlocal
cd /d "%~dp0"
if not exist ASchool.exe (
  call Build.bat
  if errorlevel 1 goto failure
)
python Tools\generate.py
if errorlevel 1 goto failure
start "" "%~dp0ASchool.exe"
exit /b 0
:failure
echo ASchool: generation or build failed. Check the messages above.
pause
exit /b 1
