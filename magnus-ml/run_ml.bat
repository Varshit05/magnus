@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "VENV_PYTHON=%SCRIPT_DIR%..\magnus-ml-venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
    echo Virtual environment not found at "%VENV_PYTHON%"
    exit /b 1
)

cd /d "%SCRIPT_DIR%"
"%VENV_PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
