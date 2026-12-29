# Full automated suite: backend (pytest + ruff), frontend (type-check + vitest) and, with -E2E, Playwright
# against running dev servers (.\scripts\dev.ps1 in another window, seeded data).
param([switch]$E2E, [switch]$Live)
. "$PSScriptRoot\_common.ps1"
Set-Location $Root
Start-Db
$failed = @()
Set-Location $Backend
uv run ruff check app tests; if ($LASTEXITCODE) { $failed += 'ruff' }
if ($Live) { uv run pytest -m live } else { uv run pytest -q }
if ($LASTEXITCODE) { $failed += 'pytest' }
Set-Location $Frontend
npm run typecheck; if ($LASTEXITCODE) { $failed += 'typecheck' }
npx vitest run; if ($LASTEXITCODE) { $failed += 'vitest' }
if ($E2E) { npx playwright test; if ($LASTEXITCODE) { $failed += 'playwright' } }
if ($failed.Count) { Write-Host "`nFAILED: $($failed -join ', ')" -ForegroundColor Red; exit 1 }
Write-Host "`nAll requested suites passed." -ForegroundColor Green
