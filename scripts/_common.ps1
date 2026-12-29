# Shared helpers. Dot-source from the other scripts.
$ErrorActionPreference = 'Stop'
# Normalise the drive letter to upper case: Vite/Vitest load modules twice on Windows when the
# working directory is spelled "c:\..." instead of "C:\...".
$Root = (Get-Item (Join-Path $PSScriptRoot '..')).FullName
$Root = $Root.Substring(0, 1).ToUpper() + $Root.Substring(1)
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'

function Assert-Command($name, $hint) {
  if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name not found. $hint" }
}

function Wait-Db {
  for ($i = 0; $i -lt 40; $i++) {
    $state = docker inspect -f '{{.State.Health.Status}}' truevalue-db-1 2>$null
    if ($state -eq 'healthy') { return }
    Start-Sleep -Seconds 1
  }
  throw 'Database container did not become healthy (docker compose logs db).'
}

# Start the database only when it is not already healthy (never recreate a running container).
function Start-Db {
  $state = docker inspect -f '{{.State.Health.Status}}' truevalue-db-1 2>$null
  if ($state -ne 'healthy') {
    Write-Host 'Starting the database container...'
    # Docker Desktop occasionally stops starting containers; fail fast with a fix instead of hanging.
    $p = Start-Process -PassThru -NoNewWindow -WorkingDirectory $Root docker -ArgumentList 'compose', 'up', '-d', 'db'
    if (-not $p.WaitForExit(60000)) {
      Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
      throw "Docker did not start the database within 60 s. Restart Docker Desktop (tray icon > Restart, or run 'docker desktop restart'), wait for 'Engine running', then run this script again."
    }
  }
  Wait-Db
}
