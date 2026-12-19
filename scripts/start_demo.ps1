$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$LogDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

if (-not (Test-Path (Join-Path $Root ".env"))) {
    Write-Host "Initialisation de l'environnement de demonstration..."
    & $Py (Join-Path $Root "scripts\init_demo.py")
}

$ApiProc = Start-Process -FilePath $Py `
    -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $Root `
    -RedirectStandardOutput (Join-Path $LogDir "api_stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "api_stderr.log") `
    -PassThru -WindowStyle Hidden

Start-Sleep -Seconds 2

$UiProc = Start-Process -FilePath $Py `
    -ArgumentList @("-m", "streamlit", "run", "frontend/app.py", "--server.port", "8501", "--server.headless", "true") `
    -WorkingDirectory $Root `
    -RedirectStandardOutput (Join-Path $LogDir "ui_stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "ui_stderr.log") `
    -PassThru -WindowStyle Hidden

@{ api_pid = $ApiProc.Id; ui_pid = $UiProc.Id } | ConvertTo-Json | Set-Content (Join-Path $Root ".demo_pids.json") -Encoding utf8

Write-Host "PrevVentes demarre :"
Write-Host "  API FastAPI   : http://127.0.0.1:8000/docs"
Write-Host "  Streamlit UI  : http://127.0.0.1:8501"
Write-Host "  PIDs saved to .demo_pids.json (arret avec scripts/stop_demo.ps1)"
