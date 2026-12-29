# Development: database in Docker, API with reload on 127.0.0.1:8000, Vite on 127.0.0.1:5173.
# Staff use http://localhost:5173 (camera, speech and clipboard need a secure context: localhost qualifies).
param([switch]$Lan)
. "$PSScriptRoot\_common.ps1"
Set-Location $Root
Start-Db
$apiHost = if ($Lan) { '0.0.0.0' } else { '127.0.0.1' }
if ($Lan) { Write-Warning 'API bound to all interfaces for phone access to public QR/proposal pages. Run .\scripts\enable-lan.ps1 first.' }
# psycopg needs the selector event loop on Windows (app.loops:selector_loop).
$api = Start-Process -PassThru -NoNewWindow -WorkingDirectory $Backend uv -ArgumentList @(
  'run', 'uvicorn', 'app.main:app', '--host', $apiHost, '--port', '8000', '--reload', '--reload-dir', 'app', '--loop', 'app.loops:selector_loop')
try {
  Set-Location $Frontend
  Write-Host "`nStaff app:  http://localhost:5173   (demo users: see README)"
  Write-Host "API docs:   http://127.0.0.1:8000/docs`n"
  npx vite --host 127.0.0.1 --port 5173 --strictPort
} finally {
  if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
}
