# Opens the printable sheet of eight QR labels (sign in as a DSE, reviewer or manager, then Print).
. "$PSScriptRoot\_common.ps1"
$base = (Get-Content (Join-Path $Root '.env') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^PUBLIC_BASE_URL=' }) -replace '^PUBLIC_BASE_URL=', ''
if (-not $base -or $base -match '127\.0\.0\.1|localhost') {
  Write-Warning 'PUBLIC_BASE_URL is local: printed codes will open the scanning phone itself. Run .\scripts\enable-lan.ps1 first for phone scans.'
}
Start-Process 'http://localhost:5173/qr'
