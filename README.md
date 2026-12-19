# Campus Noise Monitoring System (CNMS) — MVP

By Adam Fazri Syahabani

Sistem IoT pemantau kebisingan lingkungan kampus berbasis ESP32 (mikrofon MEMS I2S), broker MQTT (Mosquitto), backend FastAPI + PostgreSQL, simulator skenario + virtual node, dan dashboard web sederhana.

> **Batasan Penting MVP (`cnms-guardrails`)**:
> 1. Sistem ini hanya menghasilkan **estimasi tingkat suara** (*sound level estimation*), **bukan** pengukuran terkalibrasi dan **tidak** mengklaim kepatuhan regulasi (termasuk KepMenLH 48/1996).
> 2. Perangkat **tidak pernah** menyimpan atau mengirim audio mentah; hanya statistik agregat ($L_{eq}$, $L_{max}$, $L_{min}$).
> 3. Seluruh angka dB di UI berlabel **"estimasi"** beserta status kalibrasi perangkat, dan data simulator selalu ditandai `is_simulated=true` dengan badge **DATA DUMMY**.
> 4. Seluruh nilai ambang batas awal zona masih berstatus placeholder (`TODO-VERIFY`).

---

## Struktur Monorepo

```text
.
├── backend/      # FastAPI REST API, subscriber MQTT, logika alert, JWT auth, migrasi Alembic
├── dashboard/    # Frontend web MVP (HTML + CSS + JS ES Modules + SVG chart + Nginx)
├── docs/         # ARSITEKTUR, PAYLOAD, KALIBRASI, TEST_PLAN, KLAIM_vs_TARGET, SIMULASI_HARDWARE, RUN_GUIDE, VERIFIKASI_JALAN, ROADMAP
├── firmware/     # Firmware ESP32 + INMP441 (PlatformIO/Arduino) + pustaka DSP & unit test PC
├── infra/        # docker-compose.yml (mosquitto, db, backend, dashboard, profile sim)
├── scripts/      # Skrip satu perintah demo.ps1 / stop.ps1 (dan demo.sh / stop.sh)
├── simulator/    # Generator DATA DUMMY skenario IoT & virtual_node.py (cermin DSP firmware)
└── tools/        # Skrip analisis perbandingan alat CNMS vs Sound Level Meter (SLM)
```

---

## 0. Demo Satu Perintah (Windows PowerShell — Direkomendasikan)

Prasyarat: **Docker Desktop** dalam status *Running* dan file `.env` sudah disiapkan dari `.env.example`.

```powershell
# Menjalankan stack (Mosquitto, DB, Backend, Dashboard, Simulator) + seed + virtual_node
.\scripts\demo.ps1

# Menghentikan seluruh layanan secara aman TANPA menghapus volume data (-v)
.\scripts\stop.ps1
```

*(Panduan pemula lengkap tersedia di [`docs/RUN_GUIDE.md`](docs/RUN_GUIDE.md)).*

---

## 1. Menjalankan Layanan Manual dengan Docker Compose

1. Salin templat variabel lingkungan dan isi password serta `JWT_SECRET_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(Edit `.env` dan ganti seluruh placeholder `CHANGE_ME...`).*

2. Jalankan **broker Mosquitto, database PostgreSQL, backend FastAPI, dan dashboard Nginx**:
   ```powershell
   docker compose --env-file .env -f infra/docker-compose.yml up --build -d
   ```
   - Dashboard web: `http://localhost:3000`
   - Backend API & Swagger docs: `http://localhost:8000/docs`
   - Healthcheck: `http://localhost:8000/health`

3. Isi zona placeholder (`TODO-VERIFY`), perangkat virtual, dan akun `admin`/`viewer` dari `.env`:
   ```powershell
   docker compose --env-file .env -f infra/docker-compose.yml exec -T backend python -m app.seed
   ```

---

## 2. Menjalankan Simulator Data Dummy & Virtual Node

Semua data simulator dan virtual node bertanda `is_simulated=true` (**DATA DUMMY**).

- **Simulator lewat Docker Compose (profile `sim`)**:
  ```powershell
  docker compose --env-file .env -f infra/docker-compose.yml --profile sim up --build -d
  ```
- **Simulator lewat Python CLI lokal (PowerShell dari root repo)**:
  ```powershell
  $env:PYTHONPATH = "simulator"

  # Jalankan seluruh 6 skenario uji sekali jalan (seed deterministik)
  backend\.venv\Scripts\python.exe -m simulator.cli --scenario all --seed 42 --broker 127.0.0.1 --port 1883 --delay 0.2

  # Mode streaming terus-menerus untuk Live Monitoring di dashboard
  backend\.venv\Scripts\python.exe -m simulator.cli --mode loop --seed 42 --broker 127.0.0.1 --port 1883 --delay 5.0

  # Uji cetak JSON tanpa broker MQTT (dry-run)
  backend\.venv\Scripts\python.exe -m simulator.cli --scenario all --seed 42 --dry-run --delay 0
  ```
- **Virtual Node ESP32 + I2S tanpa hardware (`simulator/virtual_node.py`)**:
  ```powershell
  # Mode end-to-end (sinyal sintetis -> emulasi I2S -> cermin DSP -> offline buffer -> MQTT)
  backend\.venv\Scripts\python.exe -m simulator.virtual_node --mode end_to_end --broker 127.0.0.1 --port 1883

  # Mode streaming berkelanjutan atau --dry-run
  backend\.venv\Scripts\python.exe -m simulator.virtual_node --mode loop --broker 127.0.0.1 --port 1883 --delay 3
  ```

---

## 3. Cara Konfigurasi & Flash Firmware ESP32 (PlatformIO)

Prasyarat: **PlatformIO CLI** (`pio`) atau ekstensi PlatformIO IDE di VS Code, serta board ESP32 + mikrofon I2S (mis. INMP441).

1. Salin file konfigurasi contoh dan isi Wi-Fi, IP LAN broker MQTT, `CNMS_DEVICE_ID`, serta `CNMS_CALIBRATION_OFFSET_DB`:
   ```powershell
   Copy-Item firmware\include\config.example.h firmware\include\config.h
   ```
   *(File `config.h` diabaikan oleh `.gitignore` agar kredensial tidak masuk ke Git).*
2. Periksa wiring pin I2S INMP441 pada [`firmware/README.md`](firmware/README.md) dan [`docs/SIMULASI_HARDWARE.md`](docs/SIMULASI_HARDWARE.md) (bertanda `TODO-VERIFY`).
3. Kompilasi, upload ke ESP32, dan monitor serial:
   ```powershell
   cd firmware
   pio run -e esp32dev
   pio run -e esp32dev -t upload
   pio device monitor -b 115200
   ```

---

## 4. Menjalankan Seluruh Test Suite Tanpa Hardware

1. **Backend (Fase 1 & 2)**:
   ```powershell
   backend\.venv\Scripts\python.exe -m pytest backend\tests -c backend\pytest.ini -v
   ```
2. **Simulator & Virtual Node (Fase 3 & Simulasi Perangkat)**:
   ```powershell
   backend\.venv\Scripts\python.exe -m pytest simulator\tests -c simulator\pytest.ini -v
   ```
3. **Dashboard Guardrail & Logika UI (Fase 4)**:
   ```powershell
   node --test dashboard\tests\dashboard_logic.test.mjs
   ```
4. **Filter *A-Weighting* 48 kHz & DSP Firmware (Fase 5)**:
   ```powershell
   firmware\.venv\Scripts\python.exe -m pytest firmware\tests -c firmware\pytest.ini -v
   ```
5. **Skrip Analisis Perbandingan SLM (Fase 6)**:
   ```powershell
   backend\.venv\Scripts\python.exe -m pytest tools\tests -c tools\pytest.ini -v
   backend\.venv\Scripts\python.exe tools\compare_to_slm.py tools\sample_slm_dummy.csv
   ```

---

## 5. Dokumentasi Lengkap

- [Panduan Menjalankan Sistem (Pemula)](docs/RUN_GUIDE.md)
- [Log Verifikasi Berjalan di Mesin Uji](docs/VERIFIKASI_JALAN.md)
- [Simulasi Perangkat Tanpa Hardware](docs/SIMULASI_HARDWARE.md)
- [Arsitektur Sistem & Skema Database](docs/ARSITEKTUR.md)
- [Kontrak Payload JSON MQTT v1](docs/PAYLOAD.md)
- [Prosedur Kalibrasi Satu Titik & Analisis SLM](docs/KALIBRASI.md)
- [Rencana Pengujian (Test Plan)](docs/TEST_PLAN.md)
- [Klaim Terbukti vs Target Belum Terbukti](docs/KLAIM_vs_TARGET.md)
- [Roadmap Fitur Lanjutan (Di Luar MVP)](docs/ROADMAP.md)
