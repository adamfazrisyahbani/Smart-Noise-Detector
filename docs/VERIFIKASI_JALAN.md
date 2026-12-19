# Log Verifikasi Berjalan — Mesin Uji Windows

Dokumen ini mencatat hasil eksekusi nyata pada komputer Windows (`2026-12-07`), memisahkan secara tegas **apa yang terbukti berjalan di mesin ini** dari **apa yang belum diuji** karena keterbatasan perangkat keras/eksternal.

## Versi Perangkat Lunak di Mesin Ini

| Komponen | Versi Teramati |
|---|---|
| **OS / Shell** | Windows + PowerShell 5.1 |
| **Docker Engine** | `29.10.1` (`build c48360f`, Linux container via WSL2) |
| **Docker Compose** | `v5.8.1` |
| **Python** | `3.12.10` (`backend\.venv` & `firmware\.venv`) |
| **Node.js / npm** | `v26.5.0` / `11.17.0` |
| **Git** | `2.56.0.windows.3` |
| **PlatformIO CLI (`pio`)** | Tidak terpasang *(dilewati sesuai aturan)* |

---

## 1. Terbukti Berjalan di Mesin Ini (Tahap 2–5, Tanggal `2026-12-07`)

| Tahap | Perintah / Pengujian | Hasil Nyata Teramati |
|---|---|---|
| **Tahap 1 & 2 (Konfigurasi & Docker)** | `docker compose --env-file .env -f infra/docker-compose.yml config --quiet` | Valid (`exit code 0`). `.env` & `config.h` terbuat tanpa secret di Git. |
| **Tahap 2 (Stack Docker)** | `docker compose --env-file .env -f infra/docker-compose.yml up --build -d` | Keempat container inti (`cnms-mosquitto`, `cnms-db`, `cnms-backend`, `cnms-dashboard`) berstatus **`Up (healthy)`**. |
| **Tahap 2 (Seed & Auth)** | `docker compose ... exec -T backend python -m app.seed` + uji HTTP API | Akun `admin` & `viewer` dibuat dan login **HTTP `200`**; 4 zona placeholder `TODO-VERIFY` tersimpan di PostgreSQL. |
| **Tahap 2 (Endpoints & Persistensi)** | `GET /health`, `GET /docs`, `GET http://127.0.0.1:3000/`, `GET /api/health`, `docker compose restart db backend` | `/health` & `/api/health` mengembalikan `db: connected, mqtt: connected`; `/docs` & `:3000/` **HTTP `200`**; setelah restart container, login `admin` & 4 zona tetap utuh di volume `postgres_data`. |
| **Tahap 3 (Dry-Run Simulator)** | `$env:PYTHONPATH="simulator"; backend\.venv\Scripts\python.exe -m simulator.cli --scenario all --seed 42 --dry-run --delay 0` | **29 pesan** (`27` measurement + `2` status) tercetak sesuai Payload v1 dengan `is_simulated: true`. |
| **Tahap 3 (Live Mosquitto + DB + API)** | `simulator.cli --scenario all --seed 42 --broker 127.0.0.1 --port 1883` + query PostgreSQL & API | Butir **a–e LULUS**: 4 perangkat masuk (`25` baris unik, `0` duplikasi pada `GROUP BY device_id, seq HAVING COUNT(*)>1`); lonjakan 1 menit tidak memicu alert; bising 3 menit memicu `threshold_exceeded`; `sensor_frozen`, penolakan `145.0 dBA`, `device_offline`, dan pulih `online` terbukti di DB & log backend. |
| **Tahap 3 (Loop Mode & Proxy Dashboard)** | `docker compose ... --profile sim up -d simulator` + polling `/api/measurements` | `seq` naik dari `111` → `114` dalam 5 detik via proxy `:3000/api/`, `is_simulated=True`, `value_label=estimasi`. |
| **Tahap 4 (Virtual Node Live MQTT)** | `backend\.venv\Scripts\python.exe -m simulator.virtual_node --mode end_to_end --broker 127.0.0.1 --port 1883 --interval-s 2` | `cnms-vnode-01` mengirim 7 pesan `seq=1..7` (termasuk 2 masuk ring buffer saat `online=False`, restart `uptime=2`, flush buffer `0`), diterima backend HTTP `200` dengan `all_sim=True`. |
| **Tahap 5 (Suite Backend)** | `backend\.venv\Scripts\python.exe -m pytest backend\tests -c backend\pytest.ini -v` | **14 passed, 0 failed** (`11.26s`, `1 warning` bawaan Starlette). |
| **Tahap 5 (Suite Simulator + Virtual Node)** | `backend\.venv\Scripts\python.exe -m pytest simulator\tests -c simulator\pytest.ini -v` | **19 passed, 0 failed** (`10.54s`: 9 skenario + 10 virtual node/DSP parity). |
| **Tahap 5 (Suite Dashboard Node)** | `node --test dashboard\tests\dashboard_logic.test.mjs` | **6 passed, 0 failed** (`0.40s`). |
| **Tahap 5 (Suite Firmware DSP)** | `firmware\.venv\Scripts\python.exe -m pytest firmware\tests -c firmware\pytest.ini -v` | **3 passed, 0 failed** (`2.36s`). |
| **Tahap 5 (Suite Tools SLM)** | `backend\.venv\Scripts\python.exe -m pytest tools\tests -c tools\pytest.ini -v` + CLI `compare_to_slm.py` | **3 passed, 0 failed** (`0.09s`), CLI keluar dengan `exit code 0`. |
| **Tahap 6 (Satu Perintah Demo & Stop)** | `.\scripts\stop.ps1` → `.\scripts\demo.ps1` + cek `/api/measurements` selang 6 detik | `stop.ps1` menghentikan stack tanpa `-v`; `demo.ps1` menyalakan seluruh 6 container (`mosquitto`, `db`, `backend`, `dashboard`, `simulator`, `virtual-node`) + `app.seed`. `cnms-sim-class-01` naik `seq 96653232 → 96653235` dan `cnms-vnode-01` naik `seq 96653227 → 96653229` (`is_simulated=True`, `label='estimasi'`). |

---

## 2. Belum Diuji (Membutuhkan Hardware / SLM / Tool Tambahan)

| Item Belum Diuji | Alasan / Prasyarat |
|---|---|
| **Kompilasi PlatformIO (`pio run -e esp32dev` & `pio test -e native`)** | PlatformIO CLI (`pio`) belum terpasang di komputer ini. |
| **Uji interaktif visual UI di Google Chrome** | Chrome remote debugging (`DevToolsActivePort`) belum aktif di mesin ini (sedangkan logika UI, proxy `/api/`, dan HTTP `200` dashboard sudah terverifikasi). |
| **Hardware fisik ESP32 + mikrofon INMP441** | Belum ada perangkat keras fisik (pin I2S, bit-shift 24-in-32, LittleFS flash nyata, NTP & Wi-Fi kampus, dan *watchdog* ESP32 belum teruji). |
| **Kalibrasi nyata terhadap *Sound Level Meter* (SLM)** | Membutuhkan SLM pembanding & sumber suara stabil; nilai akurasi, *noise floor*, *clipping*, dan konsistensi antarperangkat belum terbukti. |
| **Operasi jangka panjang (24–72 jam)** | Belum dilakukan uji *burn-in* kontinu. |
