@echo off
title Tower Defense Tetris
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" goto RUN

echo.
echo ================================================
echo   First run: setting up the Python environment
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

:RUN
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0

:FAIL
echo.
echo Setup failed. Please read the messages above.
echo See the guide for details.
echo.
pause
exit /b 1
