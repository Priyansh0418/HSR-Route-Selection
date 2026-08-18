@echo off
setlocal enabledelayedexpansion

:: ===================================================================
::  HSR Route Selection — Zero-Click Launcher  (v2.0)
::  Checks every dependency, runs tests, finds a free port, launches.
:: ===================================================================
title HSR Route Selection — Launcher

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"
set "BACKEND=%ROOT%\backend"
set "FRONTEND=%ROOT%\frontend"
set "DATA=%BACKEND%\data"
set "VENV=%ROOT%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "PIP=%VENV%\Scripts\pip.exe"
set "TOTAL=8"
set "PORT="
set "ERR="
set "ERR2="
set "ERR3="

echo.
echo  ================================================================
echo    High-Speed Rail Route Selection -- Decision Support System
echo    Mumbai . Pune . Hyderabad   AHP + MCDM + TOPSIS
echo    Zero-Click Launcher v2.0
echo  ================================================================
echo.

:: ====================================================================
:: [1/8] PYTHON INSTALLATION + VERSION
:: ====================================================================
echo [1/%TOTAL%] Checking Python installation...

where python >nul 2>&1
if %errorlevel% neq 0 (
    set "ERR=Python is not installed or not found on PATH."
    set "ERR2=Download Python 3.9+ from:  https://www.python.org/downloads/"
    set "ERR3=During setup, tick 'Add Python to PATH'."
    goto :abort
)

python -c "import sys; sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>&1
if %errorlevel% neq 0 (
    for /f "tokens=*" %%V in ('python --version 2^>^&1') do set "PY_VER=%%V"
    set "ERR=Python 3.9+ required. Found: !PY_VER!"
    set "ERR2=Download Python 3.9+ from:  https://www.python.org/downloads/"
    goto :abort
)
for /f "tokens=*" %%V in ('python --version 2^>^&1') do set "PY_VER=%%V"
echo        [OK] !PY_VER! -- meets minimum 3.9+

:: ====================================================================
:: [2/8] VIRTUAL ENVIRONMENT
:: ====================================================================
echo.
echo [2/%TOTAL%] Checking virtual environment (.venv)...

if exist "%PY%" (
    echo        [OK] Virtual environment already exists at .venv\
) else (
    echo        Creating virtual environment at .venv\ -- please wait...
    python -m venv "%VENV%"
    if %errorlevel% neq 0 (
        set "ERR=Failed to create the virtual environment."
        set "ERR2=Check write permissions in: %ROOT%"
        goto :abort
    )
    echo        [OK] Virtual environment created successfully.
)

:: ====================================================================
:: [3/8] BACKEND DEPENDENCIES
:: ====================================================================
echo.
echo [3/%TOTAL%] Checking backend Python dependencies...

if not exist "%ROOT%\requirements.txt" (
    set "ERR=requirements.txt not found in project root."
    set "ERR2=Expected at: %ROOT%\requirements.txt"
    goto :abort
)

echo        Installing / verifying packages from requirements.txt ...
"%PIP%" install --quiet --require-virtualenv -r "%ROOT%\requirements.txt"
if %errorlevel% neq 0 (
    set "ERR=pip install failed -- one or more packages could not be installed."
    set "ERR2=Check network connectivity, or inspect requirements.txt for errors."
    goto :abort
)
echo        [OK] All backend dependencies satisfied.

:: ====================================================================
:: [4/8] NODE.JS / NPM  (only if a package.json exists in the project)
:: ====================================================================
echo.
echo [4/%TOTAL%] Checking Node.js / npm...

set "PKG_JSON="
if exist "%ROOT%\package.json"     set "PKG_JSON=%ROOT%"
if exist "%FRONTEND%\package.json" set "PKG_JSON=%FRONTEND%"

if "!PKG_JSON!"=="" (
    echo        [SKIP] No package.json found -- frontend is served as static
    echo               files by FastAPI.  Node.js / npm not required.
    set "NEED_NPM=0"
    goto :step5
)

where node >nul 2>&1
if %errorlevel% neq 0 (
    set "ERR=Node.js is not installed or not found on PATH."
    set "ERR2=Download Node.js LTS from:  https://nodejs.org/en/download"
    goto :abort
)
where npm >nul 2>&1
if %errorlevel% neq 0 (
    set "ERR=npm not found on PATH (it ships with Node.js)."
    set "ERR2=Re-install Node.js from:  https://nodejs.org/en/download"
    goto :abort
)
for /f "tokens=*" %%V in ('node --version 2^>^&1') do set "NODE_VER=%%V"
echo        [OK] Node.js !NODE_VER! found.
set "NEED_NPM=1"

:: ====================================================================
:: [5/8] FRONTEND DEPENDENCIES  (npm install if package.json present)
:: ====================================================================
:step5
echo.
echo [5/%TOTAL%] Checking frontend dependencies...

if "!NEED_NPM!"=="0" (
    echo        [SKIP] Static frontend -- no node_modules required.
    goto :step6
)

if exist "!PKG_JSON!\node_modules" (
    echo        [OK] node_modules already present.
) else (
    echo        Running:  npm install  in !PKG_JSON! ...
    pushd "!PKG_JSON!"
    npm install
    popd
    if %errorlevel% neq 0 (
        set "ERR=npm install failed."
        set "ERR2=Check network connectivity and package.json for errors."
        goto :abort
    )
    echo        [OK] npm install completed successfully.
)

:: ====================================================================
:: [6/8] REQUIRED DATA FILES
:: ====================================================================
:step6
echo.
echo [6/%TOTAL%] Checking required data files...

set "DATA_FAIL=0"

if exist "%DATA%\criteria.json" (
    echo        [OK]      backend\data\criteria.json
) else (
    echo        [MISSING] backend\data\criteria.json
    set "DATA_FAIL=1"
)

if exist "%DATA%\pairwise_matrix.json" (
    echo        [OK]      backend\data\pairwise_matrix.json
) else (
    echo        [MISSING] backend\data\pairwise_matrix.json
    set "DATA_FAIL=1"
)

if exist "%DATA%\routes.geojson" (
    echo        [OK]      backend\data\routes.geojson
) else (
    echo        [MISSING] backend\data\routes.geojson
    set "DATA_FAIL=1"
)

if "!DATA_FAIL!"=="1" (
    set "ERR=One or more required data files are missing (see [MISSING] above)."
    set "ERR2=The application cannot start with incomplete data."
    set "ERR3=Re-clone the repository or restore the missing file(s)."
    goto :abort
)
echo        [OK] All required data files are present.

:: ====================================================================
:: [7/8] TEST SUITE  (pytest -- AHP, MCDM, normalize, TOPSIS)
:: ====================================================================
echo.
echo [7/%TOTAL%] Running test suite (pytest) ...
echo.

"%PY%" -m pytest "%ROOT%\tests" -v --tb=short
if %errorlevel% neq 0 (
    set "ERR=One or more tests FAILED -- see output above."
    set "ERR2=Fix the failing tests before launching the application."
    goto :abort
)
echo.
echo        [OK] All tests passed.

:: ====================================================================
:: [8/8] FIND FREE PORT, COUNTDOWN, LAUNCH
:: ====================================================================
echo.
echo [8/%TOTAL%] Detecting a free network port...
set "PORT_FILE=%TEMP%\hsr_port.txt"
set "FIND_PORT=%TEMP%\hsr_port.py"
(
    echo import socket, sys
    echo s = socket.socket(^)
    echo s.bind(('127.0.0.1', 0^)^)
    echo port = s.getsockname(^)[1]
    echo s.close(^)
    echo with open(sys.argv[1], 'w'^) as f:
    echo     f.write(str(port^)^)
) > "%FIND_PORT%"

"%PY%" "%FIND_PORT%" "%PORT_FILE%"
if %errorlevel% neq 0 (
    set "ERR=Could not run the port detection script."
    set "ERR2=Ensure Python environment is correct."
    goto :abort
)

if exist "%PORT_FILE%" (
    set /p PORT=<"%PORT_FILE%"
    del "%PORT_FILE%"
)

if "!PORT!"=="" (
    set "ERR=Could not detect a free network port."
    set "ERR2=Ensure Python socket module is functional."
    goto :abort
)
echo        [OK] Free port detected: !PORT!

echo.
echo  ================================================================
echo    All checks passed!
echo    Dashboard will be available at:  http://127.0.0.1:!PORT!
echo  ================================================================
echo.
echo  Launching in:
for /l %%i in (5,-1,1) do (
    set /p "=  %%i... " <nul
    ping 127.0.0.1 -n 2 >nul
)
echo  GO!
echo.

:: Start backend in a dedicated titled window
start "HSR Backend ^(port !PORT!^)" cmd /k "cd /d "%BACKEND%" && "%PY%" -m uvicorn main:app --host 127.0.0.1 --port !PORT! --reload"

echo  Backend server starting -- polling until ready (max 30s) ...

:: Write the health-poll script to a temp file (avoids cmd quoting hell)
set "POLL=%TEMP%\hsr_poll.py"
(
    echo import urllib.request, time, sys
    echo url = "http://127.0.0.1:" + sys.argv[1] + "/api/health"
    echo for i in range(30^):
    echo     try:
    echo         urllib.request.urlopen(url, timeout=1^)
    echo         print("  Server is ready on port " + sys.argv[1] + "."^)
    echo         sys.exit(0^)
    echo     except Exception:
    echo         time.sleep(1^)
    echo print("  WARNING: Server did not respond in 30s. Opening browser anyway."^)
    echo sys.exit(0^)
) > "%POLL%"

"%PY%" "%POLL%" "!PORT!"

:: Open browser
start "" "http://127.0.0.1:!PORT!"

echo.
echo  ================================================================
echo    Dashboard is live at:  http://127.0.0.1:!PORT!
echo.
echo    To stop the server:  close the "HSR Backend" window.
echo    This launcher window can be closed safely.
echo  ================================================================
echo.
pause
exit /b 0


:: ====================================================================
:: ABORT — print error box, pause so the user can read it, then exit
:: ====================================================================
:abort
echo.
echo  ================================================================
echo    LAUNCH ABORTED
echo  ================================================================
echo.
echo    ERROR : !ERR!
if not "!ERR2!"=="" echo    DETAIL: !ERR2!
if not "!ERR3!"=="" echo           !ERR3!
echo.
pause
exit /b 1
