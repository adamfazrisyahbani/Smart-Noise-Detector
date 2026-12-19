# Panduan Menjalankan Sistem CNMS (Untuk Pemula — Windows PowerShell)

Panduan ini membantu Anda menjalankan, membaca, menghentikan, dan mengatasi masalah umum pada **Campus Noise Monitoring System (CNMS)** di Windows.

---

## 1. Prasyarat

1. **Docker Desktop for Windows** sudah terpasang dan dalam status **Running**.
2. **Python 3.12+** (untuk virtual node lokal, unit test, dan skrip analisis SLM).
3. **Node.js 20+** (untuk menjalankan unit test dashboard `node --test`).
4. *(Opsional, hanya jika sudah punya board ESP32)*: **PlatformIO CLI (`pio`)** atau ekstensi PlatformIO IDE di VS Code.

---

## 2. Konfigurasi Awal (Sekali Saja)

1. **Variabel Lingkungan (`.env`)**:
   - Salin `.env.example` menjadi `.env`:
     ```powershell
     Copy-Item .env.example .env
     ```
   - Buka `.env` dan ganti seluruh placeholder `CHANGE_ME...` (`POSTGRES_PASSWORD`, `DATABASE_URL`, `JWT_SECRET_KEY`, `SEED_ADMIN_PASSWORD`, `SEED_VIEWER_PASSWORD`) dengan password/secret acak yang kuat. **Jangan pernah membagikan atau meng-commit `.env`.**

2. **Konfigurasi Firmware (`firmware/include/config.h`)** *(jika memakai ESP32 fisik)*:
   - Salin `firmware/include/config.example.h` menjadi `firmware/include/config.h`.
   - Isi `CNMS_WIFI_SSID`, `CNMS_WIFI_PASSWORD`, dan IP LAN PC pada `CNMS_MQTT_HOST`.

---

## 3. Menjalankan Demo Lengkap dengan Satu Perintah

Di PowerShell dari folder root proyek:

```powershell
.\scripts\demo.ps1
```

Perintah tersebut otomatis akan:
1. Menjalankan container Docker `mosquitto`, `db` (PostgreSQL 16), `backend` (FastAPI), `dashboard` (Nginx), dan `simulator` (4 perangkat virtual mode `loop`).
2. Menunggu `backend` dan `dashboard` berstatus `healthy`.
3. Menjalankan `python -m app.seed` (mengisi zona placeholder `TODO-VERIFY` dan akun `admin`/`viewer` dari `.env`).
4. Menyalakan `simulator/virtual_node.py` (cermin DSP firmware 48 kHz + emulasi I2S) di background.

Setelah selesai, buka browser ke:
- **Dashboard Web**: `http://localhost:3000`
- **API Docs (Swagger)**: `http://localhost:8000/docs`
- **Healthcheck**: `http://localhost:8000/health`

> Untuk login ke dashboard, gunakan nilai `SEED_ADMIN_USERNAME` / `SEED_ADMIN_PASSWORD` (atau `SEED_VIEWER_*`) yang tersimpan di file `.env` Anda.

---

## 4. Cara Membaca Dashboard

1. **Label `"estimasi"` & Status Kalibrasi**:
   - Setiap angka dB selalu ditulis seperti `58.2 dBA (estimasi, kalibrasi: uncalibrated)`. Ini menegaskan bahwa sistem MVP menyajikan **estimasi tingkat suara**, bukan instrumen tersertifikasi.
2. **Badge `DATA DUMMY`**:
   - Seluruh data yang berasal dari `simulator` atau `virtual_node.py` (`is_simulated=true`) selalu menampilkan badge ungu **DATA DUMMY**.
3. **Offline vs Sunyi**:
   - **Offline (`● Offline`)**: perangkat berhenti mengirim data > batas waktu atau mengirim sinyal LWT `offline`.
   - **Online — Sunyi (`▼ Online — Sunyi`)**: perangkat aktif mengirim data dan nilai dB rendah.
4. **Live Monitoring**:
   - Pilih perangkat (mis. `cnms-sim-class-01` atau `cnms-vnode-01`) untuk melihat grafik SVG bergerak setiap 5 detik.
5. **Pengaturan Zona & Kalibrasi (khusus `admin`)**:
   - Halaman **Zona & Ambang** menampilkan batas per zona berlabel `TODO-VERIFY: acuan standar belum diverifikasi`.
   - Halaman **Perangkat -> Detail** memungkinkan `admin` mengubah `calibration_offset_db` dan `calibration_status` (otomatis tercatat ke `maintenance_logs`).

---

## 5. Cara Menghentikan Sistem dengan Aman

Jalankan:

```powershell
.\scripts\stop.ps1
```

Skrip ini menghentikan `virtual_node.py` dan menjalankan `docker compose ... down` **tanpa flag `-v`**, sehingga data PostgreSQL (`postgres_data`) dan Mosquitto tetap aman tersimpan untuk sesi berikutnya.

---

## 6. Masalah Umum & Solusinya

| Masalah | Penyebab Umum | Solusi |
|---|---|---|
| **`docker` tidak dikenali di PowerShell** | Docker Desktop baru dipasang dan terminal belum dibuka ulang | Tutup lalu buka terminal baru, atau tambahkan `C:\Users\<USER>\AppData\Local\Programs\DockerDesktop\resources\bin` ke `PATH` (sudah ditangani otomatis di `scripts\demo.ps1`). |
| **`Docker Desktop belum berjalan`** | Layanan engine Docker belum aktif | Buka aplikasi **Docker Desktop**, tunggu hingga ikon pojok kiri bawah berwarna hijau (*Engine running*). |
| **Port bentrok (`3000`, `8000`, `1883`, `5432`)** | Aplikasi lain (mis. Next.js di port `3000` atau PostgreSQL/XAMPP lokal) memakai port yang sama | Matikan aplikasi bentrok sementara, **atau** ubah pemetaan port host pada `infra/docker-compose.yml` (mis. `"3001:80"` untuk dashboard, dan sesuaikan `CORS_ORIGINS` di `.env`). |
| **`No module named simulator.cli`** | Menjalankan `python -m simulator.cli` dari root tanpa `PYTHONPATH` | Gunakan `$env:PYTHONPATH = "simulator"; backend\.venv\Scripts\python.exe -m simulator.cli ...` atau jalankan dari dalam folder `simulator/`. |
| **Login dashboard gagal (`401`)** | `app.seed` belum dijalankan atau `.env` baru diubah | Jalankan `docker compose --env-file .env -f infra/docker-compose.yml exec -T backend python -m app.seed`. |

---

## 7. Cara Flash Firmware saat Hardware ESP32 + INMP441 Sudah Ada

1. Pasang kabel ESP32 ↔ INMP441 sesuai tabel wiring (`TODO-VERIFY`) di [`SIMULASI_HARDWARE.md`](SIMULASI_HARDWARE.md). **Pastikan `VDD` ke `3V3`, bukan `5V`.**
2. Lengkapi SSID Wi-Fi, password Wi-Fi, dan IP LAN PC pada `firmware/include/config.h`.
3. Pastikan port `1883` pada firewall Windows mengizinkan koneksi LAN ke Mosquitto.
4. Di komputer yang memiliki PlatformIO (`pio`):
   ```powershell
   cd firmware
   pio run -e esp32dev
   pio run -e esp32dev -t upload
   pio device monitor -b 115200
   ```
5. Setelah perangkat terhubung, lakukan kalibrasi satu titik terhadap *Sound Level Meter* (SLM) sesuai [`KALIBRASI.md`](KALIBRASI.md).
