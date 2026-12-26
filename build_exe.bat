@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Building RollsOfExile.exe and RollsOfExile-Safe.exe  (a few minutes the first time)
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
    --name RollsOfExile ^
    --icon RollsOfExile.ico ^
    --hidden-import pynput.keyboard._win32 ^
    --hidden-import pynput.mouse._win32 ^
    --add-data "data;data" ^
    poe2_roller.py || goto :fail

rem The Safe edition: no automation, and without pyautogui (the library that presses keys and clicks).
copy /y poe2_edition.py poe2_edition.full >nul
> poe2_edition.py echo EDITION = "safe"
pyinstaller --noconfirm --clean --onefile --windowed --noupx ^
    --name RollsOfExile-Safe ^
    --icon RollsOfExile.ico ^
    --hidden-import pynput.keyboard._win32 ^
    --hidden-import pynput.mouse._win32 ^
    --exclude-module pyautogui --exclude-module pymsgbox --exclude-module pytweening ^
    --exclude-module pyscreeze --exclude-module mouseinfo --exclude-module pygetwindow ^
    --add-data "data;data" ^
    poe2_roller.py
set SAFE_ERR=%errorlevel%
move /y poe2_edition.full poe2_edition.py >nul
if not "%SAFE_ERR%"=="0" goto :fail

rem PyInstaller only warns when it leaves a part out: this looks into both files.
python tools\check_build.py dist\RollsOfExile.exe dist\RollsOfExile-Safe.exe || goto :fail

echo.
echo ============================================================
echo  Finished. Two files, send either one:
echo  %~dp0dist\RollsOfExile.exe        (everything)
echo  %~dp0dist\RollsOfExile-Safe.exe   (no automation)
echo ============================================================
pause
exit /b 0

:fail
echo.
echo The build failed. Scroll up to read the error message.
pause
exit /b 1
