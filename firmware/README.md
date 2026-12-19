# Firmware ESP32 CNMS (PlatformIO + Arduino + I2S MEMS)

Firmware untuk membaca sinyal audio dari mikrofon MEMS I2S (referensi **INMP441**), menghitung **estimasi** tingkat suara ber-*A-weighting* ($L_{eq}$, $L_{max}$, $L_{min}$), menyimpannya sementara di LittleFS saat offline, dan menerbitkannya ke MQTT sesuai `docs/PAYLOAD.md`.

> **Aturan Privasi & Status Pengukuran**:
> - Perangkat **tidak pernah** merekam, menyimpan, atau mengirim audio mentah.
> - Angka dB yang dihasilkan berstatus **estimasi** memakai `CNMS_CALIBRATION_OFFSET_DB`, bukan pengukuran terkalibrasi sebelum diuji silang dengan Sound Level Meter (SLM) pembanding.

---

## 1. Alasan Pemilihan Framework & Sample Rate

- **PlatformIO + Arduino Framework (`espressif32@6.9.0`)**: Dipilih dibanding ESP-IDF murni karena lebih mudah dipelajari dan dijalankan oleh pemula (library `WiFi`, `PubSubClient`, `ArduinoJson`, `LittleFS`, dan `driver/i2s.h` ringkas), sementara logika DSP dipisahkan ke pustaka C++ murni `firmware/lib/cnms_dsp/` agar bisa diuji di PC tanpa hardware.
- **Sample Rate `48.000 Hz` (48 kHz)**:
  1. Berdasarkan teorema Nyquist-Shannon, nada uji tertinggi **10 kHz** memerlukan $f_s > 20\text{ kHz}$ untuk menghindari *aliasing*.
  2. Pada filter IIR digital yang diturunkan melalui *bilinear transform*, efek *frequency warping* di dekat frekuensi Nyquist ($f_s / 2$) menyebabkan distorsi besar jika $f_s$ terlalu mepet dengan 20 kHz. Sample rate **48 kHz** ($f_s/2 = 24\text{ kHz}$) menjaga respons *A-weighting* pada 10 kHz tetap dekat dengan target IEC 61672-1 (`-2,5 dB`) dan masih ringan diproses CPU ESP32.

---

## 2. Wiring & Format I2S INMP441 (`TODO-VERIFY`)

Berdasarkan datasheet INMP441, format keluaran adalah **Standard I²S** *two's complement* **24-bit dalam slot 32-bit** (*MSB-first*, 64 siklus `SCK` per frame stereo `WS`).

| Pin INMP441 | Fungsi | Pin Default ESP32 (`TODO-VERIFY`) |
|---|---|---|
| `VDD` | Catu daya 1.8V–3.3V | `3V3` (JANGAN ke 5V!) |
| `GND` | Ground | `GND` |
| `L/R` | Pemilih channel (`GND` = Left, `VDD` = Right) | `GND` (Left channel) |
| `SCK` | Serial Clock (`BCLK`) | `GPIO 26` (`CNMS_I2S_SCK_PIN`) |
| `WS` | Word Select (`LRCLK`) | `GPIO 25` (`CNMS_I2S_WS_PIN`) |
| `SD` | Serial Data Output | `GPIO 33` (`CNMS_I2S_SD_PIN`) |

> `TODO-VERIFY`: Periksa kembali pinout board devkit ESP32 spesifik yang Anda pakai dan verifikasi pergeseran bit 24-bit dalam `int32_t` (`raw_sample >> 8`) pada perangkat keras aktual.

---

## 3. Verifikasi Filter A-Weighting (IEC 61672-1)

Koefisien 3 stage IIR biquad pada `firmware/lib/cnms_dsp/cnms_dsp.h` diturunkan dari pole/zero IEC 61672-1 via *bilinear transform* dengan *pre-warping* $f_4 = 12194{,}217\text{ Hz}$ pada $f_s = 48000\text{ Hz}$:

| Frekuensi Uji | Target Desain IEC 61672-1 | Respons Terukur `cnms_dsp` (`float32`) | Catatan |
|---|---|---|---|
| **100 Hz** | `-19,1 dB` | **`-19,18 dB`** | Selisih `-0,08 dB` |
| **1 kHz** | `0,0 dB` *(referensi)* | **`0,00 dB`** | Referensi 0 dB |
| **10 kHz** | `-2,5 dB` | **`-1,90 dB`** | Selisih `+0,60 dB` akibat *zero* di Nyquist pada transformasi bilinear |

---

## 4. Konfigurasi & Pengujian Tanpa Hardware

1. Salin `firmware/include/config.example.h` menjadi `firmware/include/config.h` dan isi SSID Wi-Fi, IP broker MQTT, serta `CNMS_DEVICE_ID`.
2. **Menjalankan unit test filter A-weighting & DSP di PC (Python/NumPy)**:
   ```bash
   pytest firmware/tests -v
   ```
3. **Kompilasi & Flash ESP32 (pada PC dengan PlatformIO terpasang)**:
   ```bash
   cd firmware
   pio run -e esp32dev
   pio run -e esp32dev -t upload
   pio test -e native
   ```
