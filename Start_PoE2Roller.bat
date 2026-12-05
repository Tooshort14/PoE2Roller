@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-PoE2Roller.ps1"
if errorlevel 1 pause
