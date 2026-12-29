# Deliberate, owner-run step so phones on the same Wi-Fi can open the public QR car pages and shared proposals.
# It edits .env only. It does NOT change the firewall or the network profile: it prints the commands for you to
# run as Administrator. Staff screens stay on the laptop (http://localhost:5173). Plain HTTP over LAN means
# phones lose native share/clipboard; the PDF download still works.
param([string]$Ip)
. "$PSScriptRoot\_common.ps1"
Set-Location $Root

# Pick the adapter that actually reaches the router (has a default gateway). Virtual adapters such as
# "vEthernet (Default Switch)" (WSL/Hyper-V/Docker) have none and are not reachable from a phone.
$cfg = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } |
  Select-Object -First 1
if (-not $Ip) {
  if (-not $cfg) { throw 'No connected network with a router found. Join the Wi-Fi first, or pass -Ip 192.168.x.y' }
  $Ip = $cfg.IPv4Address.IPAddress
}
$netCategory = if ($cfg) { (Get-NetConnectionProfile -InterfaceIndex $cfg.InterfaceIndex).NetworkCategory } else { 'Unknown' }
$base = "http://${Ip}:8000"
if (-not (Test-Path .env)) { throw 'Run .\scripts\setup.ps1 first.' }

$lines = [System.IO.File]::ReadAllLines((Join-Path $Root '.env')) |
  ForEach-Object { $_.TrimStart([char]0xFEFF) } |
  Where-Object { $_ -notmatch '^(PUBLIC_BASE_URL|APP_BIND|ALLOWED_ORIGINS)=' }
$lines += "PUBLIC_BASE_URL=$base"
$lines += 'APP_BIND=0.0.0.0'
$lines += "ALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000,$base"
# UTF-8 without BOM: a BOM would hide the first variable from python-dotenv and Docker Compose.
[System.IO.File]::WriteAllLines((Join-Path $Root '.env'), [string[]]$lines, (New-Object System.Text.UTF8Encoding $false))

Write-Host "PUBLIC_BASE_URL set to $base via '$($cfg.InterfaceAlias)' (QR labels now point there)."
Write-Host "`nRun these in an Administrator PowerShell:"
if ($netCategory -ne 'Private') {
  Write-Warning "This network is marked '$netCategory'. The rule below only opens Private networks."
  Write-Host "  # Only if this is your own trusted Wi-Fi (home/office), mark it Private:"
  Write-Host "  Set-NetConnectionProfile -InterfaceIndex $($cfg.InterfaceIndex) -NetworkCategory Private"
}
Write-Host "  New-NetFirewallRule -DisplayName 'TrueValue demo 8000' -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Private -Action Allow"
Write-Host "`nThen restart: .\scripts\dev.ps1 -Lan   (or: docker compose up -d app)"
Write-Host "Rebuild the SPA if you changed it (cd frontend; npx vite build), then print new labels: .\scripts\print-qr.ps1"
Write-Host "To undo: remove the three lines above from .env, delete the firewall rule, and restore the network profile."
