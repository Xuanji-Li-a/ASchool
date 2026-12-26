@echo off
cd /d "%~dp0"
call UE5.bat Walk
if errorlevel 1 pause
