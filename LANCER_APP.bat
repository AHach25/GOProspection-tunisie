@echo off
cd /d "%~dp0"
title Advans Tunisie - Prospection Commerciale

if not exist ".venv\Scripts\python.exe" (
    echo ========================================================
    echo   Premiere installation en cours... Patientez SVP.
    echo ========================================================
    python --version >nul 2>&1
    if errorlevel 1 (
        echo [ERREUR] Python n'est pas installe sur ce PC.
        echo Installez Python 3.11+ depuis python.org en cochant "Add Python to PATH".
        pause
        exit /b 1
    )
    python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    ".venv\Scripts\python.exe" -m playwright install chromium
)

".venv\Scripts\python.exe" run_app.py
pause