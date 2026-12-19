# Kontrak Payload JSON MQTT — Versi 1

Dokumen ini merupakan **sumber kebenaran** kontrak data antara firmware ESP32, simulator, dan backend CNMS. Jika ada perubahan field di masa depan, perbarui dokumen ini terlebih dahulu dan naikkan `schema_version`.

## 1. Topik MQTT

| Kegunaan | Pola Topik | QoS Disarankan | Keterangan |
|---|---|---|---|
| Data pengukuran agregat | `cnms/v1/{device_id}/measurement` | QoS 1 | Dikirim periodik per `interval_s` (mis. 60 detik) dan saat mengirim ulang buffer offline. |
| Status perangkat (LWT) | `cnms/v1/{device_id}/status` | QoS 1 (Retained) | Payload string/JSON sederhana bernilai `online` saat terhubung dan `offline` melalui *Last Will and Testament* (LWT) saat koneksi terputus mendadak. |

> **Aturan Privasi**: Payload **tidak boleh** memuat audio mentah, sampel PCM, maupun rekaman suara dalam bentuk apa pun. Hanya statistik tingkat suara agregat yang diizinkan.

---

## 2. Spesifikasi Field Payload Measurement (`schema_version = 1`)

| Field | Tipe | Wajib | Contoh | Keterangan |
|---|---|---|---|---|
| `schema_version` | `int` | Ya | `1` | Versi kontrak payload. Harus bernilai `1`. |
| `device_id` | `string` | Ya | `"cnms-dummy-01"` | Pengenal unik perangkat (harus konsisten dengan `{device_id}` pada topik MQTT). |
| `seq` | `int` | Ya | `1042` | Nomor urut bilangan bulat non-negatif (`>= 0`) yang terus naik per perangkat. Dipakai backend bersama `device_id` untuk mencegah duplikasi saat kirim ulang (*idempotency*). |
| `ts_utc` | `string` | Ya | `"2026-01-01T03:00:00Z"` | Stempel waktu ISO 8601 dalam UTC (dari NTP pada perangkat nyata). |
| `interval_s` | `int` | Ya | `60` | Durasi jendela agregasi dalam detik (`> 0`, misal `60`). |
| `leq_dba_est` | `float` | Ya | `48.2` | **Estimasi** *Equivalent Continuous Sound Level* ber-*A-weighting* (dBA). **Bukan** pengukuran terkalibrasi. |
| `lmax_dba_est` | `float` | Ya | `61.0` | **Estimasi** tingkat suara maksimum dalam interval. |
| `lmin_dba_est` | `float` | Ya | `41.5` | **Estimasi** tingkat suara minimum dalam interval. |
| `calibration_status` | `string` | Ya | `"uncalibrated"` | Nilai yang diizinkan: `"uncalibrated"`, `"single_point"`, atau `"validated"`. |
| `rssi` | `int` | Ya | `-61` | Kekuatan sinyal Wi-Fi dalam dBm (umumnya `-120` s.d. `0`). |
| `uptime_s` | `int` | Ya | `86400` | Lama perangkat menyala sejak boot terakhir dalam detik (`>= 0`). |
| `firmware_version` | `string` | Ya | `"0.1.0"` | Versi semantic firmware pengirim. |
| `is_simulated` | `bool` | Ya | `true` | Wajib `true` untuk seluruh data dari simulator (**DATA DUMMY**), dan `false` untuk perangkat fisik. |

---

## 3. Contoh Payload (DATA DUMMY)

```json
{
  "schema_version": 1,
  "device_id": "cnms-dummy-01",
  "seq": 1042,
  "ts_utc": "2026-01-01T03:00:00Z",
  "interval_s": 60,
  "leq_dba_est": 48.2,
  "lmax_dba_est": 61.0,
  "lmin_dba_est": 41.5,
  "calibration_status": "uncalibrated",
  "rssi": -61,
  "uptime_s": 86400,
  "firmware_version": "0.1.0",
  "is_simulated": true
}
```

---

## 4. Aturan Validasi Awal

> `TODO-VERIFY: rentang angka dan toleransi waktu berikut adalah batas awal MVP dan harus disesuaikan setelah uji nyata dengan perangkat fisik.`

1. **Konsistensi statistik dB**:
   - Wajib memenuhi `lmin_dba_est <= leq_dba_est <= lmax_dba_est`.
2. **Rentang dB masuk akal (`TODO-VERIFY`)**:
   - Nilai `lmin_dba_est`, `leq_dba_est`, dan `lmax_dba_est` di luar rentang `20.0` s.d. `120.0` dBA ditolak oleh backend dan dicatat alasannya di log (tidak dibuang diam-diam).
3. **Validasi timestamp**:
   - `ts_utc` wajib berformat ISO 8601 dengan informasi zona waktu (`Z` atau offset UTC) dan tidak boleh berada terlalu jauh di masa depan (toleransi awal: maksimal `+300` detik dari waktu server UTC, `TODO-VERIFY`).
4. **Idempotensi `(device_id, seq)`**:
   - Backend menyimpan pasangan unik `(device_id, seq)`. Jika pesan dengan pasangan tersebut sudah tersimpan, pesan dianggap duplikat pengiriman ulang yang sah dan diabaikan secara idempoten (tanpa error dan tanpa baris ganda).
5. **Catatan risiko reset `seq` (untuk Fase 5)**:
   - Firmware ESP32 harus menyimpan `seq` secara persisten di penyimpanan non-volatil (LittleFS/NVS) agar tidak kembali ke `0` saat reboot. Penanganan otomatis bila perangkat mengalami *factory reset* (`boot_id`) dicatat pada [ROADMAP.md](ROADMAP.md).
