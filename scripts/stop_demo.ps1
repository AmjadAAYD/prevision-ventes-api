$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$PidFile = Join-Path $Root ".demo_pids.json"
if (Test-Path $PidFile) {
    $Pids = Get-Content $PidFile -Raw | ConvertFrom-Json
    foreach ($id in @($Pids.api_pid, $Pids.ui_pid)) {
        if ($id) {
            Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
        }
    }
    Remove-Item $PidFile -Force
    Write-Host "Processus de demo arretes."
} else {
    Write-Host "Aucun fichier .demo_pids.json trouve."
}
