@echo off
setlocal
cd /d "%~dp0..\.."
if not defined ASCHOOL_BLENDER for /d %%d in ("F:\Blender\blender-*-windows-x64") do if exist "%%d\blender.exe" set "ASCHOOL_BLENDER=%%d\blender.exe"
if not defined ASCHOOL_BLENDER set "ASCHOOL_BLENDER=blender"
python -c "import PIL,numpy" || goto fail
"%ASCHOOL_BLENDER%" -b --factory-startup --disable-autoexec tongji-jiading.blend --python-exit-code 1 --python Tools\jiading_extract.py || goto fail
call Tools\ortho.bat || goto fail
cd /d "%~dp0..\.."
if "%~1"=="" (
  python Tools\jiading_tiles.py
) else (
  python Tools\jiading_tiles.py --guide "%~1"
)
if errorlevel 1 goto fail
del /q "Build\JiadingMap\ortho.bin" "Build\JiadingMap\ortho.rgba"
echo Jiading map ready. Open Layout.bat.
exit /b 0
:fail
echo Jiading map build failed.
pause
exit /b 1
