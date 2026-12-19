#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ ! -f .env ]; then
  echo "File .env belum ada. Salin .env.example ke .env terlebih dahulu." >&2
  exit 1
fi

docker compose --env-file .env -f infra/docker-compose.yml --profile sim up --build -d
docker compose --env-file .env -f infra/docker-compose.yml exec -T backend python -m app.seed

echo "Dashboard Web   : http://localhost:3000"
echo "Backend API     : http://localhost:8000/docs"
echo "Kredensial Demo : lihat SEED_ADMIN_* / SEED_VIEWER_* di file .env"
echo "Menghentikan    : ./scripts/stop.sh"
