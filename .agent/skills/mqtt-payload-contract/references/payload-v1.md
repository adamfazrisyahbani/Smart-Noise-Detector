# Payload v1 (topik: cnms/v1/{device_id}/measurement)

| Field | Tipe | Keterangan |
|---|---|---|
| schema_version | int | 1 |
| device_id | string | unik per perangkat |
| seq | int | naik terus per perangkat, dipakai mencegah duplikasi saat kirim ulang |
| ts_utc | string | ISO 8601 UTC, dari NTP |
| interval_s | int | panjang jendela agregasi (mis. 60) |
| leq_dba_est | float | estimasi Leq A-weighted (BUKAN pengukuran terkalibrasi) |
| lmax_dba_est | float | estimasi Lmax |
| lmin_dba_est | float | estimasi Lmin |
| calibration_status | string | uncalibrated / single_point / validated |
| rssi | int | kekuatan Wi-Fi (dBm) |
| uptime_s | int | detik sejak boot |
| firmware_version | string | |
| is_simulated | bool | true untuk data dummy |

## Contoh (DUMMY)
```json
{"schema_version":1,"device_id":"cnms-dummy-01","seq":1042,"ts_utc":"2026-01-01T03:00:00Z",
 "interval_s":60,"leq_dba_est":48.2,"lmax_dba_est":61.0,"lmin_dba_est":41.5,
 "calibration_status":"uncalibrated","rssi":-61,"uptime_s":86400,
 "firmware_version":"0.1.0","is_simulated":true}
```

## Aturan validasi awal (TODO-VERIFY: sesuaikan setelah uji nyata)
- lmin <= leq <= lmax. dB di luar rentang masuk akal (mis. <20 atau >120) ditolak dan dicatat.
- ts_utc tidak boleh jauh di masa depan.
- Pesan dengan (device_id, seq) yang sudah ada diabaikan (idempoten).
- Last-will topik: cnms/v1/{device_id}/status (online/offline).
