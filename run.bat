@echo off
setlocal
title Daily Brew Tech Suite - Server

echo ==================================================
echo   Daily Brew Tech Suite - Starting Server
echo ==================================================
echo.

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Setup has not been completed. Virtual environment not found.
    echo Please run setup.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo [ERROR] Could not activate virtual environment.
    pause
    exit /b 1
)

python -c "import flask" >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Flask is not installed in the virtual environment.
    echo Please run setup.bat to install dependencies.
    pause
    exit /b 1
)

echo [OK] Virtual environment active.
echo [INFO] Starting Flask server at http://127.0.0.1:5000
echo [INFO] Press Ctrl+C to stop the server.
echo.

python app.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Application exited with an error.
    pause
    exit /b 1
)
