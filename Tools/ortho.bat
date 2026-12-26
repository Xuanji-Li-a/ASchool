@echo off
setlocal
cd /d "%~dp0.."
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT exit /b 1
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
cl /nologo /O2 /EHsc /std:c++17 /utf-8 /Fo:Build\JiadingMap\ortho.obj Native\ortho.cpp /Fe:Build\JiadingMap\ortho.exe || exit /b 1
cd Build\JiadingMap
ortho.exe
exit /b %errorlevel%
