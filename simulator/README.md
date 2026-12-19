# Simulator Skenario IoT CNMS

Simulator Python untuk menerbitkan **DATA DUMMY** (`is_simulated=true`) ke broker MQTT guna menguji alur ingest, idempotensi, dan logika alert backend tanpa hardware ESP32.

## Perangkat Virtual (4 Node)

| Device ID | Zona Target (Placeholder `TODO-VERIFY`) | Skenario Utama |
|---|---|---|
| `cnms-sim-lib-01` | Perpustakaan Pusat - Ruang Baca | `normal` |
| `cnms-sim-class-01` | Gedung Kuliah A - Ruang Kelas | `spike` (lonjakan sesaat) & `sustained` (bising berkepanjangan) |
| `cnms-sim-canteen-01` | Kantin Pusat - Area Makan | `outage_recovery` (putus internet, LWT offline/online, kirim ulang `seq` + duplikat) |
| `cnms-sim-gate-01` | Gerbang Utama - Pos Gerbang | `frozen_invalid` (sensor beku 5x + nilai tidak wajar > 120 dBA + pulih) |

## Cara Menjalankan

1. **Dry-run (tanpa broker MQTT)**:
   ```bash
   python -m simulator.cli --scenario all --seed 42 --dry-run --delay 0
   ```

2. **Kirim seluruh skenario uji sekali jalan ke Mosquitto lokal**:
   ```bash
   python -m simulator.cli --scenario all --seed 42 --broker localhost --port 1883 --delay 0.2
   ```

3. **Mode streaming berkelanjutan (untuk demo live dashboard)**:
   ```bash
   python -m simulator.cli --mode loop --seed 42 --broker localhost --port 1883 --delay 5.0
   ```

4. **Jalankan uji otomatis skenario & integrasi backend**:
   ```bash
   pytest simulator/tests -v
   ```
