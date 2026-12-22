@echo off
setlocal
cd /d "%~dp0"
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT (echo Install Visual Studio C++ desktop workload & exit /b 1)
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
if not exist Build mkdir Build
python Tools\generate.py || exit /b 1
cl /nologo /std:c++17 /EHsc /utf-8 /O2 /MT /Fo:Build\check.obj Native\check.cpp /Fe:Build\check.exe || exit /b 1
Build\check.exe || exit /b 1
if "%1"=="check" exit /b 0
cl /nologo /std:c++17 /EHsc /utf-8 /O2 /MT /Fo:Build\main.obj Native\main.cpp /Fe:ASchool.exe /link /SUBSYSTEM:WINDOWS user32.lib gdi32.lib d3d11.lib d3dcompiler.lib || exit /b 1
