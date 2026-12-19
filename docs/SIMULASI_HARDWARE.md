# Simulasi Perangkat Keras Tanpa Hardware Fisik (ESP32 + I2S)

Dokumen ini menjelaskan cara kerja [`simulator/virtual_node.py`](../simulator/virtual_node.py) sebagai simulasi alur perangkat keras **ESP32 + mikrofon MEMS I2S (INMP441)** menggunakan **cermin Python (mirror)** dari logika DSP C++ di [`firmware/lib/cnms_dsp/`](../firmware/lib/cnms_dsp/cnms_dsp.h).

> **Penegasan Penting**:
> - Cermin DSP Python di `virtual_node.py` **bukan** biner firmware ESP32 asli yang dikompilasi ke mikrokontroler.
> - Seluruh angka dB tetap berstatus **estimasi** dengan `is_simulated = true` (**DATA DUMMY**).

---

## 1. Diagram Alur End-to-End (Bagian Disimulasikan vs Nyata)

```mermaid
flowchart LR
    subgraph SIM["Disimulasikan oleh simulator/virtual_node.py (Cermin Python)"]
        SRC["Sumber Suara Sintetis<br/>(Hening, Percakapan, 1 kHz, Lonjakan, Bising Lama)"]
        MIC["Emulasi Mikrofon MEMS I2S<br/>(24-bit signed dalam slot 32-bit, TODO-VERIFY)"]
        ESP["Cermin DSP ESP32 (48 kHz)<br/>A-Weighting Biquad -> RMS -> Leq + Ring Buffer"]
        WIFI["Emulasi Wi-Fi & Lifecycle<br/>(Reconnect, LWT, Heartbeat, Restart)"]
        SRC --> MIC --> ESP --> WIFI
    end

    subgraph REAL["Layanan Nyata Berjalan di Docker Compose"]
        MQTT["Broker MQTT<br/>(Mosquitto :1883)"]
        BE["Backend FastAPI<br/>(Validasi, Idempotensi, Alert)"]
        DB[("PostgreSQL 16<br/>(Volume Persisten)")]
        UI["Dashboard Web<br/>(Nginx :3000, Badge DATA DUMMY)"]
        MQTT --> BE --> DB --> BE --> UI
    end

    WIFI -->|"MQTT JSON v1<br/>is_simulated = true"| MQTT
```

---

## 2. Apa yang Dibuktikan vs Apa yang Tidak Dibuktikan

| Apa yang **DIBUKTIKAN** oleh Simulasi Ini | Apa yang **TIDAK DIBUKTIKAN** (Wajib Uji Hardware & SLM) |
|---|---|
| 1. Pembacaan parameter langsung dari kode/konfigurasi firmware (`kSampleRateHz = 48000`, koefisien `kAWeighting48kStages`, dan `CNMS_CALIBRATION_OFFSET_DB`). | 1. **Perilaku elektrik & akustik INMP441 nyata** (sensitivitas aktual per unit, efek lubang casing, dan arah datang suara). |
| 2. Alur pemrosesan sinyal *A-weighting -> RMS 1s -> agregasi Leq/Lmax/Lmin* dengan cermin DSP Python menghasilkan estimasi konsisten terhadap target sinyal sintetis di PC. | 2. **Noise floor nyata** akibat derau PCB, regulator tegangan 3.3V ESP32, dan interferensi jalur I2S. |
| 3. Emulasi konversi paket 24-bit dalam slot 32-bit tanpa kehilangan bit signifikan secara matematis. | 3. **Respons frekuensi mikrofon MEMS nyata** di seluruh pita suara kampus (termasuk frekuensi rendah & tinggi). |
| 4. Mekanisme offline ring buffer terbatas: saat koneksi putus data ditampung terurut `seq`, dan saat pulih terkirim ulang tanpa duplikasi di backend. | 4. **Akurasi dB terkalibrasi**: tidak menggantikan kalibrasi 1 titik & multi-kondisi terhadap *Sound Level Meter* (SLM) di [`KALIBRASI.md`](KALIBRASI.md). |
| 5. Perilaku `seq` persisten saat restart (`uptime_s` reset ke 0), *Last-Will* (`offline`/`online`), dan validasi penuh oleh Mosquitto -> FastAPI -> PostgreSQL -> Dashboard. | 5. **Ketahanan Wi-Fi, timing DMA I2S, LittleFS flash wear, watchdog ESP32, dan konsumsi daya** jangka panjang pada perangkat fisik. |

---

## 3. Tabel Wiring Referensi ESP32 ↔ INMP441 (`TODO-VERIFY`)

Berdasarkan datasheet INMP441 dan konfigurasi awal pada [`firmware/include/config.h`](../firmware/include/config.h):

| Pin Modul INMP441 | Fungsi | Pin Default ESP32 (`TODO-VERIFY`) | Keterangan |
|---|---|---|---|
| `VDD` | Catu daya (`1.8V–3.3V`) | `3V3` | **Jangan hubungkan ke `5V`/`VIN`**, dapat merusak mikrofon MEMS. |
| `GND` | Referensi ground | `GND` | Hubungkan ke ground yang sama dengan ESP32. |
| `L/R` | Pemilih channel I2S | `GND` | `GND` = Channel **Left** (cocok dengan `I2S_CHANNEL_FMT_ONLY_LEFT`). |
| `SCK` | *Serial Clock* (`BCLK`) | `GPIO 26` (`CNMS_I2S_SCK_PIN`) | `TODO-VERIFY`: sesuaikan dengan pinout board ESP32 devkit Anda. |
| `WS` | *Word Select* (`LRCLK`) | `GPIO 25` (`CNMS_I2S_WS_PIN`) | `TODO-VERIFY`: pastikan tidak bentrok dengan periferal lain. |
| `SD` | *Serial Data Output* | `GPIO 33` (`CNMS_I2S_SD_PIN`) | `TODO-VERIFY`: jalur data masuk I2S ESP32 (`24-bit` dalam slot `32-bit`). |

---

## 4. Catatan Opsional: Emulator ESP32 Online (Wokwi) — `TODO-VERIFY`

- Emulator seperti **Wokwi** (`TODO-VERIFY`) dapat digunakan untuk memverifikasi kompilasi firmware Arduino/PlatformIO, alur logika Wi-Fi/NTP, LittleFS, dan publikasi MQTT virtual di browser.
- Namun, untuk mikrofon MEMS I2S **INMP441**, Wokwi tidak menyediakan sumber suara akustik fisik bawaan; diperlukan *custom chip* Wokwi atau injeksi data I2S sintetis (`TODO-VERIFY` pada dokumentasi resmi Wokwi Custom Chips). Karena itu, untuk tahap tanpa hardware di repo ini, cermin DSP di `simulator/virtual_node.py` tetap dipakai sebagai verifikasi utama konsep perangkat keras tanpa menginstal emulator tambahan.

---

## 5. Cara Menjalankan Simulasi Perangkat

```powershell
# Mode uji kering tanpa broker MQTT
backend\.venv\Scripts\python.exe -m simulator.virtual_node --mode end_to_end --dry-run

# Mode end-to-end ke broker Mosquitto Docker (seed=42)
backend\.venv\Scripts\python.exe -m simulator.virtual_node --mode end_to_end --broker 127.0.0.1 --port 1883

# Mode streaming loop ke Mosquitto Docker
backend\.venv\Scripts\python.exe -m simulator.virtual_node --mode loop --broker 127.0.0.1 --port 1883 --delay 3
```
