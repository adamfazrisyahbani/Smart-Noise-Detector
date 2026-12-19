# ==============================================================================
# Menghentikan demo CNMS secara aman TANPA menghapus volume database (-v).
# ==============================================================================

$ErrorActionPreference = "Continue"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$dockerBinCandidates = @(
    "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin",
    "C:\Program Files\Docker\Docker\resources\bin"
)
foreach ($binDir in $dockerBinCandidates) {
    if ((Test-Path $binDir) -and ($env:PATH -notlike "*$binDir*")) {
        $env:PATH = "$binDir;$env:PATH"
    }
}

$EnvFile = Join-Path $RepoRoot ".env"
$ComposeFile = Join-Path $RepoRoot "infra\docker-compose.yml"

# Menggunakan 'down' TANPA '-v' agar data PostgreSQL & Mosquitto tetap tersimpan
docker compose --env-file $EnvFile -f $ComposeFile --profile sim down
Write-Host "Seluruh container CNMS dihentikan (volume data tetap dipertahankan)." -ForegroundColor Green
