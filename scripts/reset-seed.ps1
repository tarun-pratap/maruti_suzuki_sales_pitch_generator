# Wipe demo data and reload the fictional seed (eight Noida cars, a second test dealer, users for every role).
# -Keep: re-run the idempotent seed without wiping (a second run reports "unchanged").
# -Docker: run inside the Compose app container instead of the local venv.
param([switch]$Keep, [switch]$Docker)
. "$PSScriptRoot\_common.ps1"
$args2 = @('-m', 'app.seed')
if (-not $Keep) { $args2 += '--reset' }
if ($Docker) {
  Set-Location $Root
  docker compose exec app python @args2
} else {
  Set-Location $Backend
  uv run alembic upgrade head
  uv run python @args2
}
