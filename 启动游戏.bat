@echo off
title Tower Defense Tetris
cd /d "%~dp0"

rem ---- 1. if venv exists, quickly verify pygame can be imported ----
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" setup_env.py --verify >nul 2>nul
    if not errorlevel 1 goto RUN
    echo.
    echo [warn] Python environment is incomplete, repairing...
    echo.
)

rem ---- 2. install / repair using a system Python ----
echo.
echo ================================================
echo   Setting up the Python environment
echo   (needs internet, about 1-2 minutes)
echo ================================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 setup_env.py
) else (
    python setup_env.py
)

if errorlevel 1 goto FAIL
if not exist ".venv\Scripts\pythonw.exe" goto FAIL

".venv\Scripts\python.exe" setup_env.py --verify >nul 2>nul
if errorlevel 1 goto FAIL

:RUN
start "" ".venv\Scripts\pythonw.exe" bootstrap.py
exit /b 0

:FAIL
echo.
echo ================================================
echo   Setup FAILED - see the messages above
echo ================================================
echo.
echo   Most common cause: Python 3.14 has no official pygame wheel.
echo     - Delete the .venv folder, then run this script again.
echo     - Or install Python 3.12 / 3.13 from python.org
echo.
pause
exit /b 1
