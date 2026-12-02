# Start AI Marketing Intelligence (Windows PowerShell)
# Run this script from the project root.

Write-Host "Starting AI Marketing Intelligence..." -ForegroundColor Cyan
$root = $PSScriptRoot

# ── Kill anything on port 8000 ──────────────────────────────────────────────
$pids = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
if ($pids) {
    $pids | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
    Write-Host "Cleared port 8000." -ForegroundColor Yellow
}

# ── Backend ──────────────────────────────────────────────────────────────────
$backendDir = Join-Path $root "backend"
$venvPython = Join-Path $backendDir "venv\Scripts\python.exe"
$pythonExe = if (Test-Path $venvPython) { $venvPython } else { "python" }

Write-Host "Starting backend on http://localhost:8000 ..." -ForegroundColor Green
$backend = Start-Process -FilePath "powershell" -ArgumentList @(
    "-NoProfile", "-Command",
    "Set-Location '$backendDir'; `$env:USE_TF='0'; `$env:TRANSFORMERS_NO_TF='1'; & '$pythonExe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
) -PassThru
Start-Sleep -Seconds 3

# ── Frontend ─────────────────────────────────────────────────────────────────
$frontendDir = Join-Path $root "frontend"
Write-Host "Starting frontend on http://localhost:3000 ..." -ForegroundColor Green
$frontend = Start-Process -FilePath "powershell" -ArgumentList @(
    "-NoProfile", "-Command",
    "Set-Location '$frontendDir'; npm run dev"
) -PassThru

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Backend:  http://localhost:8000" -ForegroundColor White
Write-Host "  API Docs: http://localhost:8000/docs" -ForegroundColor White
Write-Host "  Frontend: http://localhost:3000" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop." -ForegroundColor Gray
Write-Host "Backend PID: $($backend.Id)  Frontend PID: $($frontend.Id)"

# Keep alive
try { while ($true) { Start-Sleep -Seconds 5 } }
finally {
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
    Write-Host "Servers stopped." -ForegroundColor Red
}
