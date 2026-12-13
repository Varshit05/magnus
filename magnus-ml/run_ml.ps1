$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path (Split-Path -Parent $ScriptDir) "magnus-ml-venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython"
}

Set-Location $ScriptDir
& $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
