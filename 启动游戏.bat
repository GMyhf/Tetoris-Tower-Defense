@echo off
title Tower Defense Tetris
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    echo [1/2] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 goto FAIL
    echo [2/2] Installing dependencies...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto FAIL
)

start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0

:FAIL
echo.
echo Setup failed. Please install Python 3.10+ and add it to PATH.
pause
exit /b 1
