# One-time local setup: tools check, .env, dependencies, database, migrations, seed.
. "$PSScriptRoot\_common.ps1"
Assert-Command docker 'Install Docker Desktop.'
Assert-Command uv 'Install uv: https://docs.astral.sh/uv/'
Assert-Command npm 'Install Node.js 24 LTS.'

Set-Location $Root
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
  $bytes = New-Object byte[] 48
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $secret = [Convert]::ToBase64String($bytes)
  $lines = (Get-Content .env) -replace '^SESSION_SECRET=.*$', "SESSION_SECRET=$secret"
  # UTF-8 without BOM (Windows PowerShell's -Encoding utf8 adds one, which hides the first variable).
  [System.IO.File]::WriteAllLines((Join-Path $Root '.env'), [string[]]$lines, (New-Object System.Text.UTF8Encoding $false))
  Write-Host 'Created .env with a fresh SESSION_SECRET. Add OPENAI_API_KEY / OPENAI_MODEL / OPENAI_FAST_MODEL privately if you have them.'
}

Start-Db

Set-Location $Backend
uv python install 3.12
uv sync
uv run playwright install chromium
uv run alembic upgrade head
uv run python -m app.seed

Set-Location $Frontend
npm ci --no-audit --no-fund
npx playwright install chromium
npx vite build
Write-Host "`nSetup complete. Start the dev servers with: .\scripts\dev.ps1"
