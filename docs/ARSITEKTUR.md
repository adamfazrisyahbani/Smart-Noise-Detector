# Arsitektur Sistem — Campus Noise Monitoring System (CNMS)

## 1. Posisi Teknis & Batasan MVP

Dalam pemantauan suara, terdapat tiga tingkatan yang **wajib dibedakan**:
1. **Deteksi suara**: Sekadar mengetahui ada/tidaknya suara melewati ambang mentah.
2. **Estimasi tingkat suara *(cakupan MVP CNMS)***: Menghitung angka pendekatan $L_{eq}$, $L_{max}$, dan $L_{min}$ ber-*A-weighting* dengan parameter kalibrasi per perangkat (`calibration_offset_db`), tanpa jaminan kepatuhan instrumen kelas standar sebelum divalidasi.
3. **Pengukuran terkalibrasi**: Pengukuran yang telah diuji silang dengan *sound level meter* (SLM) terkalibrasi/kalibrator akustik dan terdokumentasi batas kesalahannya.

Oleh karena itu:
- Seluruh nilai dB pada sistem MVP ini berstatus **estimasi** dan menampilkan `calibration_status` perangkat.
- Sistem **tidak pernah** mengklaim "akurat", "sesuai standar", atau "patuh regulasi" (misalnya KepMenLH 48/1996, yang mengatur kebisingan lingkungan kawasan dan bukan otomatis batas ruang dalam) tanpa bukti uji terdokumentasi.
- **Privasi audio**: Perangkat ESP32 **tidak pernah** merekam, menyimpan, atau mengirim audio mentah ke jaringan. Hanya angka agregat yang dikirimkan.

---

## 2. Diagram Alur Data End-to-End

```mermaid
flowchart LR
    ESP["ESP32 + Mikrofon I2S<br/>(DSP Lokal & Ring Buffer)"] -->|"MQTT JSON v1<br/>cnms/v1/{device_id}/measurement"| MQTT["Broker MQTT<br/>(Eclipse Mosquitto)"]
    SIM["Simulator Python<br/>(is_simulated = true)"] -->|"MQTT JSON v1<br/>(DATA DUMMY)"| MQTT
    MQTT -->|"Subscribe & Validasi<br/>Pydantic"| SUB["Backend Subscriber<br/>(FastAPI Worker)"]
    SUB -->|"Insert Idempoten<br/>(device_id, seq)"| DB[("PostgreSQL 16<br/>(TimescaleDB Opsional)")]
    SUB -->|"Evaluasi Alert<br/>Zona & Cooldown"| DB
    DB -->|"Query & Agregasi"| API["Backend REST API<br/>(FastAPI + JWT)"]
    API -->|"HTTP JSON"| UI["Dashboard Web<br/>(Label Estimasi & DATA DUMMY)"]
```

*Catatan penulisan diagram*: Seluruh alur di atas memisahkan jalur pengumpulan data asinkron (MQTT) dari jalur penyajian data (REST API) agar koneksi perangkat yang putus-sambung tidak memblokir antarmuka pengguna.

---

## 3. Penjelasan Komponen & Alasan Pemilihan Stack

| Komponen | Pilihan Teknologi | Alasan Pemilihan (Ramah Pemula) |
|---|---|---|
| **Node Sensor (Fase 5)** | **ESP32 + PlatformIO (Framework Arduino)** | Framework Arduino dipilih dibanding ESP-IDF karena sintaks dan library Wi-Fi, I2S, LittleFS, NTP, dan MQTT lebih ringkas bagi pemula. Logika pemrosesan sinyal (filter A-weighting, RMS, $L_{eq}$) tetap dipisahkan dari kode I/O agar bisa diuji unit di PC tanpa hardware. |
| **Message Broker** | **Eclipse Mosquitto** | Broker MQTT ringan, standar industri IoT, mendukung QoS 1 dan *Last Will and Testament* (LWT) untuk deteksi perangkat offline. |
| **Backend & Subscriber** | **Python FastAPI + Pydantic + SQLAlchemy + Alembic** | Satu bahasa (Python) untuk backend, simulator, dan skrip analisis kalibrasi; validasi payload sangat jelas dengan Pydantic serta dokumentasi OpenAPI otomatis. |
| **Database** | **PostgreSQL 16** *(TimescaleDB opsional)* | PostgreSQL standar mudah dijalankan di Docker dan mendukung *unique constraint* serta indexing waktu dengan baik untuk skala kampus MVP. Opsi migrasi ke ekstensi TimescaleDB (*hypertable*) dicatat di [ROADMAP.md](ROADMAP.md). |
| **Dashboard (Fase 4)** | **Frontend Web Sederhana** | Fokus pada halaman inti MVP dengan tampilan responsif dan pemisahan jelas antara data lapangan dan **DATA DUMMY**. |

---

## 4. Skema Database & Penjelasan Relasi

Skema database dikelola menggunakan **Alembic** di `backend/alembic/`. Berikut relasi antar 7 tabel utama:

```mermaid
erDiagram
    locations ||--o{ zones : "memiliki"
    zones ||--o{ devices : "menempatkan"
    devices ||--o{ measurements : "mengirim"
    devices ||--o{ alerts : "memicu"
    zones ||--o{ alerts : "berdasarkan_ambang"
    devices ||--o{ maintenance_logs : "dicatat_pada"
    users ||--o{ maintenance_logs : "dilakukan_oleh"

    locations {
        int id PK
        string name
        string building
        text description
        timestamptz created_at
    }
    zones {
        int id PK
        int location_id FK
        string name
        float noise_threshold_dba_est
        int consecutive_minutes_n
        int cooldown_minutes
        text threshold_note
        timestamptz updated_at
    }
    devices {
        int id PK
        string device_id UK
        int zone_id FK
        string name
        string hardware_model
        string firmware_version
        float calibration_offset_db
        string calibration_status
        timestamptz last_seen_at
        string status
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    measurements {
        bigint id PK
        string device_id FK
        int seq
        timestamptz ts_utc
        int interval_s
        float leq_dba_est
        float lmax_dba_est
        float lmin_dba_est
        string calibration_status
        int rssi
        int uptime_s
        string firmware_version
        boolean is_simulated
        timestamptz received_at
    }
    alerts {
        bigint id PK
        string device_id FK
        int zone_id FK
        string alert_type
        string status
        string severity
        text message
        float value_dba_est
        float threshold_dba_est
        boolean is_simulated
        timestamptz triggered_at
        timestamptz resolved_at
        timestamptz last_notified_at
    }
    users {
        int id PK
        string username UK
        string full_name
        string password_hash
        string role
        boolean is_active
        timestamptz created_at
    }
    maintenance_logs {
        int id PK
        string device_id FK
        int performed_by_user_id FK
        string action_type
        text notes
        float old_offset_db
        float new_offset_db
        timestamptz created_at
    }
```

### Detail Tabel & Aturan Desain

1. **`locations`**: Area fisik besar di kampus (mis. Gedung Perpustakaan, Gedung Kuliah A, Kantin Pusat).
2. **`zones`**: Sub-area di dalam lokasi yang memiliki aturan ambang batas sendiri (`noise_threshold_dba_est`, `consecutive_minutes_n`, `cooldown_minutes`).
   - **Penting**: Ambang batas **bukan** satu angka global. Nilai awal diisi placeholder dengan keterangan `TODO-VERIFY: acuan standar belum diverifikasi`.
3. **`devices`**: Inventaris node sensor (`device_id` unik, mis. `cnms-lib-01`).
   - Menyimpan `calibration_offset_db` (default `0.0`, dapat diubah via API `PATCH /devices/{id}/calibration`) dan `calibration_status` (`uncalibrated`, `single_point`, `validated`).
   - Menyimpan `last_seen_at` dan `status` (`online`, `offline`, `unknown`) agar UI membedakan **perangkat offline** dari **kondisi sunyi**.
4. **`measurements`**: Data agregat kebisingan per interval.
   - Memiliki **`UNIQUE (device_id, seq)`** sehingga apabila koneksi sempat terputus dan perangkat/simulator mengirim ulang paket dengan `seq` yang sama, backend tidak akan menyimpan duplikasi (*idempoten*).
   - Memiliki index komposit `(device_id, ts_utc)` untuk mempercepat query grafik rentang waktu dan agregasi menit/jam.
5. **`alerts`**: Catatan kejadian peringatan (`threshold_exceeded`, `device_offline`, `sensor_frozen`, `anomaly`) dengan status `active`/`resolved` dan penanda `is_simulated`.
6. **`users`**: Pengguna dashboard/API dengan peran `admin` (dapat mengubah kalibrasi & ambang zona) atau `viewer` (hanya baca).
7. **`maintenance_logs`**: Jejak audit tindakan perawatan atau perubahan `calibration_offset_db` pada perangkat (`old_offset_db` -> `new_offset_db`).
