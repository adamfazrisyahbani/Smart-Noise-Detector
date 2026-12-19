# Klaim vs Target — Campus Noise Monitoring System (CNMS)

Dokumen ini memisahkan secara transparan antara **apa yang sudah terbukti melalui pengujian otomatis** dan **apa yang masih berupa target dan wajib diuji di lingkungan nyata**.

> **Status Sistem Saat Ini**: Seluruh pembacaan kebisingan pada MVP CNMS berstatus **estimasi** (*sound level estimation*), **bukan** pengukuran terkalibrasi dan **tidak** mengklaim kepatuhan regulasi (termasuk KepMenLH 48/1996).

---

## 1. Sudah Terbukti (Dengan Bukti Uji Otomatis)

| Aspek | Bukti Pengujian | Ruang Lingkup & Catatan |
|---|---|---|
| **Skema 7 tabel & Migrasi Alembic** | `backend/tests/test_phase1_foundation.py` (`alembic upgrade head` & `downgrade base`) | Diuji pada SQLite sementara; memastikan 7 tabel dan constraint unik `(device_id, seq)` terbentuk bersih. |
| **Kontrak Payload JSON v1 & Penolakan Data Tidak Wajar** | `backend/tests/test_phase1_foundation.py`, `backend/tests/test_phase2_ingest_and_alerts.py` | Validasi Pydantic menolak dB di luar `20.0–120.0`, `lmin > leq`, JSON rusak, dan timestamp jauh di masa depan, serta mencatat alasannya di logger `cnms.ingest`. |
| **Idempotensi Kirim Ulang (`device_id`, `seq`)** | `backend/tests/test_phase2_ingest_and_alerts.py`, `simulator/tests/test_simulator_scenarios.py` | Pengiriman ulang paket dengan `(device_id, seq)` yang sama tidak menambah baris ganda di tabel `measurements`. |
| **Logika Alert & Cooldown** | `backend/tests/test_phase2_ingest_and_alerts.py`, `simulator/tests/test_simulator_scenarios.py` | Lonjakan 1 menit diabaikan; bising >= N menit berturut-turut memicu `threshold_exceeded` dengan `cooldown_minutes`; deteksi `device_offline` dan `sensor_frozen` beserta auto-resolve berfungsi pada uji ingest. |
| **REST API, Agregasi Energi $L_{eq}$, & RBAC JWT** | `backend/tests/test_phase2_api_and_auth.py` | Login JWT (`PyJWT` + `bcrypt`), `401` tanpa token, `403` untuk `viewer` pada endpoint tulis, `200` untuk `admin` + audit `maintenance_logs`, dan agregasi logaritmik `minute`/`hour`. |
| **Simulator 4 Perangkat Virtual (`is_simulated=true`)** | `simulator/tests/test_simulator_scenarios.py` | Seed deterministik, seluruh pesan bertanda `is_simulated=true`, dan semua 6 skenario wajib lulus ekspektasi baris DB & alert terhadap ingest backend. |
| **Format UI, Badge `DATA DUMMY`, & Guardrail Teks** | `dashboard/tests/dashboard_logic.test.mjs` (`node --test`) | Memastikan angka dB selalu berlabel `estimasi` + status kalibrasi, `DATA DUMMY` muncul untuk simulasi, `Offline` dibedakan dari `Sunyi`, dan tidak ada kata `"akurat"` / `"sesuai standar"`. |
| **Respons Filter *A-Weighting* 48 kHz & Agregasi DSP** | `firmware/tests/test_a_weighting_and_dsp.py` (Python/NumPy) | Koefisien C++ di `cnms_dsp.h` diuji nada sinus `float32`: `1 kHz = 0.00 dB`, `100 Hz = -19.18 dB`, `10 kHz = -1.90 dB` (selisih `+0.60 dB` dari `-2.5 dB` IEC 61672-1 akibat zero Nyquist bilinear); offset kalibrasi menggeser dB secara eksak. |
| **Skrip Analisis Perbandingan SLM** | `tools/tests/test_compare_to_slm.py` | Memverifikasi rumus `bias (dB)`, `MAE (dB)`, `RMSE (dB)`, korelasi Pearson `r`, dan saran `calibration_offset_db = -bias`. |

---

## 2. Target yang Masih Harus Diuji (Belum Terbukti)

| Aspek | Kondisi Saat Ini | Yang Dibutuhkan untuk Pembuktian |
|---|---|---|
| **Orkestrasi `docker compose up` (Mosquitto + PostgreSQL 16 + Backend + Dashboard)** | Berkas `infra/docker-compose.yml` valid secara YAML, namun `docker` belum terpasang di mesin pengujian saat ini. | Jalankan `docker compose --env-file .env -f infra/docker-compose.yml up --build` pada mesin dengan Docker Desktop / Engine, lalu uji `/health` dan alur simulator -> dashboard. |
| **Verifikasi Interaktif UI 7 Halaman di Browser** | Server statis & backend lokal merespons HTTP `200`, namun koneksi Chrome DevTools belum aktif di mesin ini. | Buka `http://localhost:3000` (Docker) atau `http://127.0.0.1:5173` (lokal) dan verifikasi seluruh 7 halaman di desktop dan ponsel sesuai [`TEST_PLAN.md`](TEST_PLAN.md) item #8. |
| **Kompilasi PlatformIO ESP32 & Test Native C++** | Kode firmware & test Unity sudah ditulis, namun `pio` dan `g++` belum terpasang di mesin ini. | Jalankan `pio run -e esp32dev` dan `pio test -e native` di PC yang memiliki PlatformIO/C++ compiler. |
| **Hardware Fisik ESP32 + Mikrofon I2S (INMP441)** | Belum ada pengujian perangkat keras fisik (pin GPIO, alignment 24-bit dalam slot 32-bit, LittleFS flash ring buffer, NTP nyata). | Rakit node ESP32 + INMP441, verifikasi item `TODO-VERIFY` I2S, dan jalankan uji putus Wi-Fi nyata (`TEST_PLAN.md` item #6). |
| **Akurasi Kalibrasi & Konsistensi Antarperangkat vs SLM** | Batas `|bias| <= 2,0 dB`, `MAE <= 2,5 dB`, `r >= 0,90`, serta selisih antarunit `<= 2,0 dB` masih berstatus **target, belum terbukti**. | Lakukan prosedur [`KALIBRASI.md`](KALIBRASI.md) terhadap SLM pembanding di berbagai tingkat suara & ruangan, lalu analisis dengan `tools/compare_to_slm.py`. |
| **Ambang Batas Zona Kampus** | Seluruh nilai di `seed.py` & `scenarios.py` adalah placeholder `TODO-VERIFY`. | Tentukan ambang batas spesifik tiap zona berdasarkan kajian kebutuhan kampus, bukan asumsi global. |
| **Operasi Jangka Panjang (24–72 Jam)** | Belum diuji *burn-in* kontinu. | Jalankan uji ketahanan 24–72 jam sesuai `TEST_PLAN.md` item #10. |
