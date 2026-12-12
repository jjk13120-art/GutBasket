@echo off
setlocal enabledelayedexpansion
title Daily Brew Tech Suite - Windows Setup

echo ==================================================
echo   Daily Brew Tech Suite - Windows Setup
echo ==================================================
echo.

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10 or higher from https://www.python.org/
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [OK] Found Python %PYVER%

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10 or higher is required. Found %PYVER%.
    pause
    exit /b 1
)

if not exist "venv" (
    echo [STEP] Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [OK] Virtual environment already exists.
)

call venv\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)

echo [STEP] Installing dependencies from requirements.txt...
python -m pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

if not exist "database" mkdir database
if not exist "ai-logs" mkdir ai-logs

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [OK] Created .env from .env.example (edit .env to add LLM_API_KEY if desired).
    )
) else (
    echo [OK] Existing .env preserved.
)

echo [STEP] Initializing SQLite database (existing data will NOT be overwritten)...
python -c "from database.seed import seed_database; res = seed_database(); print('[DB]', res)"
if %errorlevel% neq 0 (
    echo [ERROR] Database initialization failed.
    pause
    exit /b 1
)

echo.
echo ==================================================
echo   Setup Complete!
echo   Run run.bat to start Daily Brew Tech Suite.
echo ==================================================
pause
