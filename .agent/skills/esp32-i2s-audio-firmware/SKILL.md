---
name: esp32-i2s-audio-firmware
description: Firmware ESP32 dengan mikrofon MEMS I2S (mis. INMP441) untuk estimasi Leq ber-A-weighting, buffering offline, dan publikasi MQTT. Gunakan saat menulis atau menguji kode firmware atau pemrosesan sinyal audio.
---

# Firmware ESP32 + Mikrofon I2S

## Instruksi
1. Pisahkan logika pemrosesan sinyal (filter, RMS, agregasi) dari kode I/O agar bisa diuji di PC tanpa hardware.
2. Pipeline: sampel I2S -> A-weighting (IIR biquad) -> RMS -> Leq per jendela 1 s -> agregasi per interval kirim (mis. 60 s: Leq, Lmax, Lmin) -> MQTT.
3. Verifikasi dari datasheet/dokumentasi resmi: format data I2S (INMP441 24-bit dalam slot 32-bit), pin, sensitivitas, noise floor. Tandai TODO-VERIFY bila belum pasti.
4. Pilih sample rate cukup tinggi untuk mencakup 10 kHz (jelaskan alasannya di dokumen).
5. Test A-weighting di PC (Python/NumPy) dengan nada uji. Nilai perkiraan: ~0 dB di 1 kHz, ~-19 dB di 100 Hz, ~-2,5 dB di 10 kHz. TODO-VERIFY ke IEC 61672 atau sumber resmi.
6. Konversi ke dB hanya lewat calibration_offset_db. Jangan hardcode rumus tegangan-ke-dB.
7. Offline: ring buffer di LittleFS dengan batas ukuran, kirim ulang berurutan memakai seq. Sinkron waktu via NTP.
8. Reconnect Wi-Fi/MQTT otomatis, watchdog, last-will MQTT, TLS bila memungkinkan.
9. Konfigurasi di config.h yang TIDAK di-commit; sediakan config.example.h.
10. Jangan pernah mengirim atau menyimpan audio mentah.
