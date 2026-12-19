# ==============================================================================
# Satu perintah untuk menjalankan demo end-to-end CNMS di Windows (PowerShell).
# Menjalankan: Mosquitto, PostgreSQL, Backend, Dashboard, Simulator (4 node),
# Virtual Node (cermin DSP firmware), serta seed database.
# ==============================================================================

$ErrorActionPreference = "Stop"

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

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker CLI tidak ditemukan. Pastikan Docker Desktop sudah terpasang."
    exit 1
}

docker info --format "{{.ServerVersion}}" | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Desktop belum berjalan. Jalankan Docker Desktop terlebih dahulu lalu ulangi."
    exit 1
}

$EnvFile = Join-Path $RepoRoot ".env"
$ComposeFile = Join-Path $RepoRoot "infra\docker-compose.yml"
if (-not (Test-Path $EnvFile)) {
    Write-Error "File .env belum ditemukan. Salin .env.example ke .env dan isi secret terlebih dahulu."
    exit 1
}

Write-Host "[1/3] Menjalankan stack Docker Compose (mosquitto, db, backend, dashboard, simulator, virtual-node)..." -ForegroundColor Cyan
docker compose --env-file $EnvFile -f $ComposeFile --profile sim up --build -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/3] Menunggu backend dan dashboard siap (healthy)..." -ForegroundColor Cyan
$deadline = (Get-Date).AddSeconds(90)
while ((Get-Date) -lt $deadline) {
    $beHealth = docker inspect --format "{{.State.Health.Status}}" cnms-backend 2>$null
    $uiHealth = docker inspect --format "{{.State.Health.Status}}" cnms-dashboard 2>$null
    if ($beHealth -eq "healthy" -and $uiHealth -eq "healthy") {
        break
    }
    Start-Sleep -Seconds 2
}
$beFinal = docker inspect --format "{{.State.Health.Status}}" cnms-backend 2>$null
$uiFinal = docker inspect --format "{{.State.Health.Status}}" cnms-dashboard 2>$null
if ($beFinal -ne "healthy" -or $uiFinal -ne "healthy") {
    Write-Error "Layanan belum healthy (backend=$beFinal, dashboard=$uiFinal). Periksa 'docker compose logs'."
    exit 1
}

Write-Host "[3/3] Menjalankan seed zona placeholder (TODO-VERIFY) & akun pengguna..." -ForegroundColor Cyan
docker compose --env-file $EnvFile -f $ComposeFile exec -T backend python -m app.seed
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Green
Write-Host " CNMS DEMO BERHASIL BERJALAN (DATA DUMMY / ESTIMASI)" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Green
Write-Host " Dashboard Web   : http://localhost:3000"
Write-Host " Backend API     : http://localhost:8000/docs  (Health: /health)"
Write-Host " Kredensial Demo : lihat SEED_ADMIN_USERNAME / SEED_ADMIN_PASSWORD"
Write-Host "                   dan SEED_VIEWER_* di file .env (jangan disebar)"
Write-Host " Perangkat Aktif : 4 node simulator + cnms-vnode-01 (virtual node)"
Write-Host " Catatan         : Angka dB berlabel 'estimasi' & data bertanda DATA DUMMY."
Write-Host " Menghentikan    : .\scripts\stop.ps1"
Write-Host "=================================================================" -ForegroundColor Green
