@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Building PoE2Roller.exe  (takes a few minutes the first time)
echo ============================================================

set PY=
where py >nul 2>nul && set PY=py -3
if "%PY%"=="" where python >nul 2>nul && set PY=python
if "%PY%"=="" (
    echo.
    echo Python 3 was not found on this computer.
    echo Install it from https://www.python.org/downloads/ and tick "Add Python to PATH",
    echo then run this file again. You only need Python on the computer that BUILDS the exe.
    pause
    exit /b 1
)

%PY% -m venv .build-venv || goto :fail
call .build-venv\Scripts\activate.bat || goto :fail
python -m pip install --upgrade pip || goto :fail
pip install -r requirements.txt || goto :fail

pyinstaller --noconfirm --clean --onefile --windowed --noupx ^
    --name PoE2Roller ^
    --hidden-import pynput.keyboard._win32 ^
    --hidden-import pynput.mouse._win32 ^
    --add-data "data;data" ^
    poe2_roller.py || goto :fail

echo.
echo ============================================================
echo  Finished. Send this one file to anyone:
echo  %~dp0dist\PoE2Roller.exe
echo ============================================================
pause
exit /b 0

:fail
echo.
echo The build failed. Scroll up to read the error message.
pause
exit /b 1
