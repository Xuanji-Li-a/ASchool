@echo off
setlocal
cd /d "%~dp0..\.."
if not defined ASCHOOL_BLENDER for /d %%d in ("F:\Blender\blender-*-windows-x64") do if exist "%%d\blender.exe" set "ASCHOOL_BLENDER=%%d\blender.exe"
if not defined ASCHOOL_BLENDER set "ASCHOOL_BLENDER=blender"
python -c "import cv2,numpy" || goto fail
"%ASCHOOL_BLENDER%" -b --factory-startup --disable-autoexec tongji-jiading.blend --python-exit-code 1 --python Tools\jiading_meshes.py || goto fail
python -X utf8 Tools\jiading_buildings.py --install || goto fail
echo Open or reload Layout.bat to view the survey.
exit /b 0
:fail
echo Jiading building extraction failed.
pause
exit /b 1
