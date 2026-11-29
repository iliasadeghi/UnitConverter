@echo off
REM ==========================================================================
REM  Build script for Unit Converter
REM    1. finds Python 3.11+        2. creates/updates the .venv
REM    3. installs requirements     4. runs the tests (stops if any fail)
REM    5. builds dist\UnitConverter.exe with PyInstaller
REM  Usage: double-click it, or run "build.bat" from a terminal.
REM ==========================================================================
setlocal
REM Always work in the folder this script is in (handles paths with spaces).
cd /d "%~dp0"

echo.
echo [1/5] Looking for Python 3.11 or newer...
set "PY="
py -3.14 -c "import sys" >nul 2>&1 && set "PY=py -3.14"
if not defined PY py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY (
    echo ERROR: Python was not found. Install it from https://www.python.org/downloads/
    goto :fail
)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo ERROR: Python 3.11 or newer is required.
    goto :fail
)
echo       Using: %PY%

echo.
echo [2/5] Preparing the virtual environment (.venv)...
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv
    if errorlevel 1 goto :fail
)
set "VPY=%~dp0.venv\Scripts\python.exe"

echo.
echo [3/5] Installing requirements...
"%VPY%" -m pip install --quiet --upgrade pip
"%VPY%" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto :fail

echo.
echo [4/5] Running the tests...
"%VPY%" -m pytest
if errorlevel 1 (
    echo ERROR: Some tests failed, so the .exe was not built.
    goto :fail
)

echo.
echo [5/5] Building the .exe with PyInstaller...
if not exist "assets\icon.ico" "%VPY%" tools\make_assets.py
REM --onefile          : everything packed into a single .exe
REM --windowed         : no black console window behind the app
REM --collect-data     : include CustomTkinter's theme JSON files and fonts
REM --add-data         : include our own assets folder ("source;destination" on Windows)
"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name UnitConverter ^
    --icon "assets\icon.ico" ^
    --collect-data customtkinter ^
    --add-data "assets;assets" ^
    main.py
if errorlevel 1 goto :fail

if not exist "dist\UnitConverter.exe" goto :fail
echo.
echo ==========================================================================
echo  Build succeeded:  %~dp0dist\UnitConverter.exe
echo ==========================================================================
endlocal
exit /b 0

:fail
echo.
echo Build FAILED. See the messages above.
endlocal
exit /b 1
