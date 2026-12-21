@echo off
setlocal
cd /d "%~dp0..\.."

echo =======================================================
echo   Ujuzi.Space - Hackathon Demo ^& Cloudflare Tunnel Runner
echo =======================================================
echo.

:: Check for virtual environment
set DJANGO_SETTINGS_MODULE=config.settings.dev

:: Use venv python if available, otherwise system python
set PYTHON_EXE=python
if exist "venv\Scripts\python.exe" (
    set PYTHON_EXE=venv\Scripts\python.exe
)

:: Check if cloudflared is installed
where cloudflared >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] cloudflared is not installed or not in PATH.
    echo Please download it from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
    pause
    exit /b 1
)

:: Ask if user wants to seed canonical demo accounts
set /p SEED="Do you want to reset and seed canonical demo accounts for judges? (y/N): "
if /i "%SEED%"=="y" (
    echo [*] Seeding canonical accounts...
    %PYTHON_EXE% manage.py seed_canonical_data --settings=config.settings.dev --reset
)

echo.
echo [*] Starting Django server on http://127.0.0.1:8000 in background...
start "Ujuzi.Space Django Server" cmd /k "set DJANGO_SETTINGS_MODULE=config.settings.dev && %PYTHON_EXE% manage.py runserver 127.0.0.1:8000"

echo [*] Waiting 3 seconds for server initialization...
timeout /t 3 /nobreak >nul

echo.
echo =======================================================
echo [*] Starting Cloudflare Tunnel...
echo [*] Look for the URL ending with '.trycloudflare.com' below:
echo =======================================================
echo.

cloudflared tunnel --url http://127.0.0.1:8000

pause
