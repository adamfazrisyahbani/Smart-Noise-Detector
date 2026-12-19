#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

# Menggunakan 'down' TANPA '-v' agar data PostgreSQL & Mosquitto tetap tersimpan
docker compose --env-file .env -f infra/docker-compose.yml --profile sim down
