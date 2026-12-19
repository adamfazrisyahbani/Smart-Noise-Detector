# Roadmap Fitur Lanjutan (Di Luar MVP)

Dokumen ini menampung fitur dan peningkatan yang **sengaja tidak dimasukkan ke dalam MVP** agar sistem tetap sederhana, mudah diuji, dan fokus pada fondasi estimasi kebisingan kampus.

## Daftar Fitur Lanjutan (NICE TO HAVE)

1. **Visualisasi & Pelaporan Lanjutan**
   - Peta interaktif sebaran titik sensor (*noise map*) per lantai/gedung.
   - Laporan otomatis mingguan/bulanan (ekspor PDF/CSV terjadwal).
   - Analisis prediksi/peramalan tren kebisingan (*forecasting*).

2. **Skalabilitas Database & Time-Series**
   - Migrasi tabel `measurements` menjadi **TimescaleDB hypertable** beserta *continuous aggregates* (per jam/harian) dan kebijakan retensi otomatis.

3. **Peningkatan Hardware & Konektivitas**
   - Modul RTC eksternal (mis. **DS3231**) sebagai cadangan waktu presisi ketika NTP tidak tersedia saat perangkat baru menyala.
   - Dukungan komunikasi **LoRaWAN** untuk area kampus tanpa jangkauan Wi-Fi.
   - Sistem catu daya **baterai + panel surya** lengkap dengan telemetri tegangan baterai (`battery_v`).

4. **Keamanan & Keandalan Produksi**
   - Pembatasan akses broker Mosquitto berbasis username/password per perangkat dan enkripsi **MQTT over TLS (port 8883)** di lingkungan kampus terbuka.
   - Penambahan `boot_id` pada Payload v2 untuk mendeteksi *factory reset* perangkat ketika `seq` kembali ke `0`.
   - Sinkronisasi otomatis `calibration_offset_db` dari server ke perangkat ESP32 melalui topik konfigurasi MQTT (*remote calibration sync*) serta kalibrasi multi-titik.
   - Pembaruan firmware jarak jauh (**OTA Update**).
