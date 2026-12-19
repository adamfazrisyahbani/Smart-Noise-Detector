# Konsep Desain Fisik & Prototype 3D — CNMS

Dokumen ini menjelaskan rancangan konsep fisik dan visualisasi 3D interaktif untuk **SMART CAMPUS NOISE MONITORING DEVICE** (*IoT-Based Intelligent Environmental Noise Monitoring System*).

> **Penting — Batasan Tahap Konsep:**
> 1. Model 3D di [cnms-device.glb](file:///c:/Users/LENOVO/project%20IOT%20pendeteksi%20kebisingan%20polusi%20suara/dashboard/assets/models/cnms-device.glb) adalah **prototype konsep presentasi**, bukan desain manufaktur final (DFM), bukan sertifikasi keselamatan listrik, dan bukan klaim perlindungan IP rating.
> 2. Sesuai aturan proyek, perangkat lunak dan perangkat keras hanya menghitung **estimasi** tingkat suara (*Leq*, *Lmax*, *Lmin* ber-*A-weighting*) dengan parameter kalibrasi per perangkat, dan tidak pernah merekam atau mengirim audio mentah.

---

## 1. Status Komponen: Terpilih vs Usulan (Placeholder)

| ID Komponen | Nama | Status di Proyek | Dimensi / Spesifikasi |
|---|---|---|---|
| `inmp441_sensor` | Mikrofon MEMS I2S **INMP441** | **Terpilih Proyek** | Breakout PCB ~14,0 × 14,0 × 1,6 mm; paket MEMS ~4,72 × 3,76 × 1,0 mm (acuan datasheet). Pin rancangan (`TODO-VERIFY`): `SCK=GPIO26`, `WS=GPIO25`, `SD=GPIO33`, `L/R=GND`. |
| `esp32_devkit` | **ESP32-DevKitC V4** (`ESP-WROOM-32`) | **Terpilih Proyek** | PCB ~27,9 × 54,4 × 1,6 mm; header 2×19 jarak baris 25,4 mm & pitch 2,54 mm (acuan datasheet). Micro-USB 5V mengarah ke bukaan bawah. |
| `acoustic_guard` | Bezel, Mesh & Collar Akustik | **Usulan / Placeholder** | Bezel ~Ø 21 mm, bukaan efektif ~Ø 13,6 mm (estimasi konsep) dengan grille terbuka dan collar EPDM agar gelombang suara masuk bebas. |
| `carrier_pcb` | Carrier / Prototype PCB | **Usulan / Placeholder** | ~70 × 98 × 1,6 mm FR4 (estimasi konsep) dengan socket betina ESP32 & header INMP441 agar modul mudah dicabut-pasang. |
| `power_module` | Sub-Modul Daya & Proteksi 5V | **Usulan / Placeholder** | ~18 × 32 mm (estimasi konsep), terminal 5V opsional + kapasitor filter + choke + proteksi TVS (belum skema final). |
| `status_led` | Indikator Status LED & Light-Pipe | **Usulan / Placeholder** | Diffuser ~13,2 × 3,0 mm di panel muka (estimasi konsep) untuk status Wi-Fi/MQTT/Alert tanpa mengeluarkan suara. |
| `mounting_hardware` | Standoff M2.5, Sekrup M3 & Harness I2S | **Usulan / Placeholder** | 4 standoff kuningan 10 mm, 4 sekrup servis belakang, dan harness 6 kabel I2S warna-kode (estimasi konsep). |
| `front_shell` | Casing Penutup Depan (ABS Matte) | **Usulan / Placeholder** | Rakitan luar ~84 × 118 × 42 mm (estimasi konsep), kisi ventilasi samping pasif, lubang akustik atas, dan tanpa sekrup depan terlihat. |
| `back_shell` | Casing Belakang & Bracket Dinding | **Usulan / Placeholder** | Rumah belakang ABS slate + bukaan kabel bawah + 2 lubang keyhole + pelat bracket dinding/tiang ~56 × 86 mm (estimasi konsep). |

---

## 2. Pertimbangan Akustik, Termal, dan Perawatan

1. **Penempatan Sensor Suara (`INMP441`)**: Diposisikan pada zona atas casing dan terpisah dari area panas regulator/RF `ESP-WROOM-32`, dengan bukaan grille berlubang simetris di depan agar sensitivitas mikrofon tidak terhalang dinding casing.
2. **Ventilasi Samping Pasif**: Kisi louver diletakkan di sisi kiri-kanan (bukan di permukaan atas) untuk aliran udara alami sekaligus meminimalkan penumpukan debu dari atas.
3. **Akses Perawatan & Penggantian**: Casing dibuka dari 4 sekrup pojok M3 di bagian belakang; ESP32 dan INMP441 duduk di socket carrier PCB sehingga dapat dilepas saat kalibrasi atau penggantian tanpa solder ulang.

---

## 3. Perbedaan Desain Indoor vs Outdoor

- **Desain Utama (Indoor — Ruang Kelas, Koridor, Perpustakaan, Lab)**:
  Menggunakan model 3D yang ditampilkan saat ini: casing ABS matte dengan kisi ventilasi samping pasif, grille akustik langsung terbuka, dan pasokan daya USB 5V melalui alur kabel bawah.
- **Adaptasi Luar Ruangan (Semi-Outdoor / Teras — Belum Diuji IP Rating)**:
  Desain casing berventilasi pada visualisasi ini **tidak cocok** untuk area terbuka yang terkena hujan/embun. Untuk luar ruang diperlukan enclosure tertutup khusus dengan:
  - Membran hidrofobik/oleofobik (mis. ePTFE) + tudung pelindung hujan di depan port akustik;
  - *Cable gland* kedap dan gasket seal penuh di keliling casing;
  - Penghilangan ventilasi samping terbuka serta evaluasi termal tersendiri.

---

## 4. Akses & Arsitektur Viewer 3D

Model `.glb` dipisah dari kode frontend di [cnms-device.glb](file:///c:/Users/LENOVO/project%20IOT%20pendeteksi%20kebisingan%20polusi%20suara/dashboard/assets/models/cnms-device.glb) dan dirender memakai modul bersama [ViewerPanelUI.js](file:///c:/Users/LENOVO/project%20IOT%20pendeteksi%20kebisingan%20polusi%20suara/dashboard/src/viewer3d/ViewerPanelUI.js) (Three.js *vendored offline* di `dashboard/vendor/three/`):

1. **Alternatif A — Terintegrasi di Dashboard (`/product-preview`)**:
   Tersedia melalui menu sidebar **Preview Produk 3D** setelah login, lengkap dengan tombol kembali ke **Overview**.
2. **Alternatif B — Halaman Presentasi Mandiri (`/product-3d-viewer/`)**:
   Dapat dibuka langsung di browser (`http://localhost:3000/product-3d-viewer/`) **tanpa perlu login**, mendukung mode layar penuh untuk presentasi ke *stakeholder*.

Untuk memperbarui file `.glb` secara deterministik:
```bash
npm --prefix dashboard run build:glb
```
