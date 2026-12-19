---
name: fastapi-timescale-backend
description: Backend CNMS dengan FastAPI, subscriber MQTT, PostgreSQL/TimescaleDB, Alembic, dan pytest. Gunakan saat membuat endpoint, skema database, logika ingest, alert, atau autentikasi.
---

# Backend FastAPI

## Instruksi
1. Subscriber MQTT memvalidasi payload (lihat skill mqtt-payload-contract), lalu menyimpan idempoten (unique device_id + seq).
2. Tabel: locations, zones (threshold), devices (calibration_offset_db, last_seen), measurements, alerts, users, maintenance_logs. Gunakan migrasi Alembic.
3. Endpoint: GET /devices, GET /devices/{id}, PATCH /devices/{id}/calibration, GET /measurements (filter waktu, lokasi, agregasi menit/jam), GET /zones, PUT /zones/{id}/threshold, GET /alerts, GET /health.
4. Alert: lewat ambang selama N menit berturut-turut (bukan lonjakan sesaat), dengan cooldown. Deteksi offline (tak ada data > X menit) dan data beku/tidak wajar.
5. Auth JWT dengan peran admin dan viewer. Secret lewat environment variable.
6. Tulis unit test dan integration test (pytest), termasuk kasus kirim ulang tanpa duplikasi.
7. Sediakan docker-compose (mosquitto, database, backend) dan endpoint /health.
