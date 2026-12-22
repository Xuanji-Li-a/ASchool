@echo off
cd /d "%~dp0"
call UE5.bat Play
if errorlevel 1 pause
