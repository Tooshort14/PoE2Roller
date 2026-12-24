@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Making an OFFLINE copy that needs no library downloads
echo  (this computer needs internet once, to collect the libraries)
echo ============================================================

set PY=
py -3.12 --version >nul 2>nul && set PY=py -3.12
if "%PY%"=="" where py >nul 2>nul && set PY=py -3
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" (
    echo.
    echo Python 3 was not found on this computer. Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)
echo Using: %PY%
%PY% --version
echo (Python 3.12 gives the best result, because that is the version the launcher installs.)
echo.

if exist wheels rmdir /s /q wheels
%PY% -m pip wheel --wheel-dir wheels pyautogui pyperclip pynput lupa
if errorlevel 1 goto :fail

if exist _bundle rmdir /s /q _bundle
mkdir _bundle\RollsOfExile
copy /y poe2_*.py _bundle\RollsOfExile\ >nul
xcopy /e /i /q data _bundle\RollsOfExile\data >nul
copy /y Start_RollsOfExile.bat _bundle\RollsOfExile\ >nul
copy /y Start-RollsOfExile.ps1 _bundle\RollsOfExile\ >nul
copy /y README_FIRST.txt _bundle\RollsOfExile\ >nul
xcopy /e /i /q wheels _bundle\RollsOfExile\wheels >nul
powershell -NoProfile -Command "Compress-Archive -Path '_bundle\RollsOfExile' -DestinationPath 'RollsOfExile-offline.zip' -Force"
if errorlevel 1 goto :fail
rmdir /s /q _bundle

echo.
echo ============================================================
echo  Done. Send this file:  %~dp0RollsOfExile-offline.zip
echo  It still downloads Python itself if the other computer has none.
echo ============================================================
pause
exit /b 0

:fail
echo.
echo That did not work. Scroll up to read the error message.
pause
exit /b 1
