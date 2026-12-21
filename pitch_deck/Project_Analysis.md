# Project Analysis — Campus Noise Monitoring System (CNMS)

> Analisis ini disusun langsung dari source code, dokumentasi, konfigurasi, dan log verifikasi pada workspace `c:\Users\LENOVO\Smart-Noise-Detector`. Seluruh fakta membedakan secara tegas antara **implementasi aktual**, **asumsi/placeholder**, dan **rencana pengembangan**.

---

## 1. Identitas & Tujuan Proyek

- **Nama Proyek:** Campus Noise Monitoring System (CNMS) — MVP (*Smart Campus Noise Monitoring Device*).
- **Penulis Tercatat (`README.md`):** Adam Fazri Syahabani.
- **Tujuan Utama:** Menyediakan sistem pemantauan **estimasi** tingkat kebisingan lingkungan kampus berbasis IoT (node ESP32 + mikrofon MEMS I2S, broker MQTT, backend FastAPI + PostgreSQL, dan dashboard web + viewer 3D konseptual) untuk membantu pengelola kampus memantau kondisi kebisingan antar-zona secara terpusat tanpa merekam audio percakapan mentah.

---

## 2. Permasalahan & Target Pengguna

### Pain Points yang Diselesaikan
1. **Pemantauan manual bersifat sesaat:** Pengukuran insidental tidak memiliki rekam historis terstruktur per zona/lokasi maupun deteksi kebisingan berkepanjangan.
2. **Risiko privasi audio:** Sistem pemantau berbasis rekaman suara berpotensi melanggar privasi ruang kelas, perpustakaan, atau laboratorium.
3. **Koneksi kampus tidak selalu stabil & risiko data ganda:** Pengiriman langsung tanpa *buffering* atau mekanisme idempotensi rentan kehilangan data atau menyimpan duplikasi ketika Wi-Fi terputus-sambung.
4. **Satu ambang global tidak relevan:** Kebutuhan ketenangan di Perpustakaan berbeda jauh dibanding Kantin atau Gerbang Utama.

### Target Pengguna & Kebutuhan
| Peran | Implementasi di Sistem | Kebutuhan Utama |
|---|---|---|
| **Admin / Pengelola Kampus** | Role `admin` (RBAC JWT) | Memantau status seluruh zona, mengonfigurasi ambang batas per zona (`PUT /zones/{id}/threshold`), serta memperbarui `calibration_offset_db` & status kalibrasi perangkat (`PATCH /devices/{ref}/calibration`). |
| **Viewer / Staf / Pengamat** | Role `viewer` (RBAC JWT) | Melihat ringkasan lokasi, grafik *live monitoring*, data historis (`raw`/`minute`/`hour`), daftar perangkat, dan riwayat alert tanpa risiko mengubah konfigurasi (`403` untuk aksi tulis). |
| **Stakeholder / Dosen / Client (Presentasi Produk)** | Akses `/product-preview` & `/product-3d-viewer/` (tanpa wajib login) | Memahami bentuk fisik konseptual node IoT, tata letak komponen ESP32 + INMP441, dan perbedaan desain casing indoor vs adaptasi outdoor. |

---

## 3. Fitur yang Benar-Benar Sudah Diimplementasikan (Aktual)

1. **Firmware Node Sensor (`firmware/`):**
   - Pembacaan I2S 48 kHz (24-bit dalam slot 32-bit), filter IIR *A-weighting* 3-stage biquad (`cnms_dsp`), agregasi `Leq`/`Lmax`/`Lmin` memakai `CNMS_CALIBRATION_OFFSET_DB`, *ring buffer* offline LittleFS (maks. `720` record untuk interval 60 detik), nomor urut `seq` persisten, NTP UTC sync, *watchdog* 30 detik, serta publikasi MQTT JSON v1 + *Last Will and Testament* (LWT).
   - **Status:** Kode & unit test Python DSP di PC tersedia; **belum dikompilasi via `pio` dan belum diuji di hardware fisik**.
2. **Backend API & Worker MQTT (`backend/`):**
   - **Autentikasi & RBAC:** `POST /auth/login`, `GET /auth/me` (`PyJWT` HS256 + `bcrypt`).
   - **Ingest MQTT (`paho-mqtt`):** Subscribe `cnms/v1/+/measurement` & `cnms/v1/+/status`, validasi Pydantic ketat (`20.0–120.0` dBA, `lmin <= leq <= lmax`, timestamp UTC `<= +300` detik ke depan), auto-registrasi perangkat, dan penyimpanan idempoten via `UNIQUE (device_id, seq)`.
   - **Alert Engine:** Deteksi `threshold_exceeded` (harus melampaui ambang selama `>= consecutive_minutes_n` menit berturut-turut + `cooldown_minutes`), `device_offline` (via background check berkala maupun LWT), dan `sensor_frozen` (`frozen_window` nilai identik berturut-turut), lengkap dengan *auto-resolve*.
   - **REST Endpoints:** `/health`, `/devices`, `/devices/{ref}`, `/devices/{ref}/calibration`, `/measurements` (`agg=raw|minute|hour` dengan rata-rata energi logaritmik $L_{eq}$), `/alerts`, `/zones`, `/zones/{id}/threshold`.
3. **Database & Migrasi (`backend/alembic/` & PostgreSQL 16):**
   - 7 tabel relasional: `locations`, `zones`, `devices`, `measurements`, `alerts`, `users`, `maintenance_logs`.
4. **Simulator & Virtual Node (`simulator/`):**
   - CLI skenario deterministik (`seed=42`) dengan 6 skenario wajib + mode `loop` (semua payload `is_simulated=true`).
   - `virtual_node.py`: cermin Python atas koefisien DSP `cnms_dsp.h`, sinyal sintetis, emulasi format I2S 24-in-32 bit, buffer offline, dan restart `uptime_s`.
5. **Dashboard Web & Prototype 3D (`dashboard/`):**
   - SPA vanilla HTML/CSS/JS ES Modules di balik Nginx reverse proxy (`/api/` -> `backend:8000`).
   - 7 halaman MVP (`Login`, `Overview`, `Live Monitoring`, `Perangkat`, `Historical`, `Alert Center`, `Zona & Ambang`) + menu `Preview Produk 3D` (`/product-preview`) dan halaman presentasi mandiri `/product-3d-viewer/` berbasis Three.js lokal (`^0.187.0`) dan aset `.glb` (`cnms-device.glb`).
6. **Analisis Kalibrasi SLM (`tools/`):**
   - `compare_to_slm.py`: menghitung `bias (dB)`, `MAE (dB)`, `RMSE (dB)`, korelasi Pearson `r`, dan rekomendasi `calibration_offset_db = -bias` dari input CSV (`slm_db,device_db[,condition]`).
7. **Orkestrasi Docker (`infra/`, `scripts/`):**
   - `docker-compose.yml` untuk 6 layanan (`mosquitto`, `db`, `backend`, `dashboard`, plus profil `sim`: `simulator`, `virtual-node`) dan skrip `demo.ps1`/`stop.ps1` (serta `.sh`).

---

## 4. Technology Stack Aktual

| Lapisan | Teknologi & Versi Teramati | Alasan Pemilihan di Proyek |
|---|---|---|
| **Edge / Firmware** | ESP32 (`esp32dev`), Arduino framework (`espressif32@6.9.0`), PlatformIO, `PubSubClient@^2.8`, `ArduinoJson@^7.2.1`, LittleFS, I2S INMP441 | Framework Arduino lebih ringkas untuk pemula dibanding ESP-IDF; DSP dipisah di `cnms_dsp` agar bisa diuji di PC; sensor I2S digital lebih tahan derau kabel dibanding mikrofon analog. |
| **IoT Broker** | Eclipse Mosquitto `2.0` (port `1883`) | Ringan untuk Wi-Fi kampus yang putus-sambung, mendukung QoS 1 dan LWT `online`/`offline`, memisahkan jalur ingest dari REST API. |
| **Backend & Worker** | Python `3.12`, FastAPI `0.115.6`, Uvicorn `0.34.0`, Pydantic `2.10.4`, SQLAlchemy `2.0.36`, Alembic `1.14.0`, `psycopg[binary]` `3.2.3`, `paho-mqtt` `2.1.0`, `PyJWT` `2.10.1`, `bcrypt` `4.2.1` | Satu bahasa (Python) lintas backend, simulator, dan analisis kalibrasi; validasi skema jelas; dokumentasi OpenAPI otomatis di `/docs`. |
| **Database** | PostgreSQL `16-alpine` (port `5432`, volume `postgres_data`) | Stabil di Docker, mendukung constraint unik `(device_id, seq)` dan indeks `(device_id, ts_utc)`; TimescaleDB sengaja ditunda ke `ROADMAP.md` agar MVP ringan. |
| **Frontend & 3D** | HTML5 + CSS3 + JS ES Modules (tanpa bundler/framework), SVG Chart kustom, Three.js `^0.187.0` (vendored lokal), model `glTF 2.0 (.glb)`, Nginx `1.27-alpine` (port `3000`) | Menghindari kompleksitas build React/Vite, memuat aset `.glb` secara offline tanpa CDN eksternal, dan menghindari masalah CORS lewat reverse proxy `/api/`. |
| **Testing & DevOps** | `pytest` `8.3.4`, `httpx` `0.28.1`, `node --test`, Docker Engine `29.10.1`, Docker Compose `v5.8.1` | Verifikasi otomatis end-to-end tanpa ketergantungan hardware; penyebaran seragam antar-mesin. |

---

## 5. Status Validasi, Keterbatasan, & Informasi yang Belum Tersedia

### Terbukti di Lingkungan Uji (`docs/VERIFIKASI_JALAN.md` & Catatan Sesi)
- Backend pytest: **14 passed**.
- Simulator & Virtual Node pytest: **19 passed**.
- Dashboard Node unit tests: **10 passed** (6 test logika/guardrail MVP + 4 test viewer 3D/`.glb` pada update 3D terakhir; `docs/VERIFIKASI_JALAN.md` masih mencatat 6 test dari Tahap 5 sebelum penambahan 4 test 3D).
- Firmware DSP Python pytest: **3 passed** (`1 kHz = 0.00 dB`, `100 Hz = -19.18 dB`, `10 kHz = -1.90 dB`).
- Tools SLM pytest: **3 passed** + CLI `compare_to_slm.py` keluar normal (`exit code 0`).
- Docker Compose live: 6 container berjalan di Windows Docker Desktop, persistensi PostgreSQL teruji setelah restart container, dan endpoint `/assets/models/cnms-device.glb` (`1.264.712` byte) teruji HTTP `200` + ter-parse oleh `GLTFLoader`.

### Belum Tersedia / Belum Terbukti (Wajib Dinyatakan Jujur)
1. **Belum ada uji perangkat keras fisik ESP32 + INMP441:** Pin GPIO I2S (`26/25/33`), bit-shift 24-in-32 nyata, *LittleFS flash wear*, *watchdog*, dan konsumsi daya belum diuji pada board fisik (`pio` belum terpasang di mesin uji).
2. **Belum ada kalibrasi & uji komparasi nyata ke Sound Level Meter (SLM):** Target `|bias| <= 2,0 dB`, `MAE <= 2,5 dB`, `r >= 0,90`, serta konsistensi antarunit `<= 2,0 dB` berstatus **target, belum terbukti**.
3. **Ambang batas zona masih placeholder (`TODO-VERIFY`):** Nilai `50.0 / 58.0 / 70.0 / 72.0 dBA` di `seed.py` belum mewakili standar final kampus.
4. **Uji visual browser otomatis (Chrome DevTools) belum berjalan:** `DevToolsActivePort` belum aktif pada mesin uji; baru 1 tangkapan layar manual halaman Login (`localhost:3000`) yang tersedia.
5. **Pengujian beban / performa jangka panjang (24–72 jam) & query 7 hari skala produksi:** Belum dilakukan (*burn-in test* masuk `TEST_PLAN.md` #10).
6. **Model 3D masih prototype konseptual:** Belum desain manufaktur final, belum ada uji kelistrikan PCB carrier/daya, dan **belum ada klaim IP rating** untuk pemakaian luar ruang.
7. **Keamanan broker MQTT produksi:** Saat ini `mosquitto.conf` belum mengaktifkan autentikasi per perangkat / MQTT over TLS (`8883`), masuk dalam `ROADMAP.md`.
