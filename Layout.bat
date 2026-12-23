@echo off
setlocal
cd /d "%~dp0"
python -u Tools\editor.py %*
if errorlevel 1 pause
