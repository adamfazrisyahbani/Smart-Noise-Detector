# Dashboard Web MVP CNMS

Aplikasi frontend web sederhana (HTML + CSS + JavaScript ES Modules tanpa proses build) untuk memantau estimasi tingkat kebisingan kampus.

## Halaman MVP
1. **Login** (`/auth/login`)
2. **Overview** — kartu status per lokasi, jumlah perangkat online/offline, dan alert aktif
3. **Live Monitoring** — grafik SVG *real-time* $L_{eq}$ estimasi (polling 5 detik)
4. **Daftar & Detail Perangkat** — status (`Online`/`Offline`/`Sunyi`), `last_seen`, RSSI, status kalibrasi, serta ubah `calibration_offset_db` (khusus `admin`)
5. **Historical** — filter tanggal, lokasi, perangkat, serta agregasi `raw` / `minute` / `hour`
6. **Alert Center** — daftar alert `threshold_exceeded`, `device_offline`, `sensor_frozen`
7. **Pengaturan Zona & Ambang Batas** — konfigurasi ambang per zona (`TODO-VERIFY`, khusus `admin`)
8. **Preview Produk 3D** (`/product-preview` di dashboard & `/product-3d-viewer/` mandiri tanpa login) — prototype visualisasi 3D interaktif *Smart Campus Noise Monitoring Device* (Three.js offline + `.glb`)

## Cara Menjalankan

### A. Melalui Docker Compose (Direkomendasikan)
`dashboard` berjalan otomatis di `http://localhost:3000` dengan reverse proxy `/api/` ke backend.

### B. Pengembangan Lokal Tanpa Docker
1. Jalankan backend FastAPI di `http://127.0.0.1:8000`.
2. Jalankan server statis pada folder `dashboard/`:
   ```bash
   python -m http.server 5173
   ```
3. Buka `http://127.0.0.1:5173` di browser.

### C. Menjalankan Unit Test Dashboard
```bash
npm test
```
