---
name: dashboard-ui-standards
description: Standar UI dashboard CNMS. Gunakan saat membuat atau mengubah halaman web, grafik, kartu status, tabel, atau label yang menampilkan data kebisingan.
---

# Standar Dashboard

## Halaman MVP
Login; Overview; Live monitoring; Daftar dan detail perangkat; Historical; Alert center; Pengaturan zona dan ambang (admin).
Peta, laporan otomatis, dan prediksi = NICE TO HAVE (docs/ROADMAP.md).

## Aturan
1. Angka dB selalu berlabel "estimasi" dan menampilkan status kalibrasi.
2. Data is_simulated=true tampil dengan badge "DATA DUMMY".
3. Jangan memakai kata "akurat" atau "sesuai standar" di UI.
4. Setiap halaman punya state loading, kosong, dan error.
5. Responsif (ponsel dan desktop). Warna status jangan jadi satu-satunya penanda (tambah ikon/teks).
6. Perangkat offline dibedakan jelas dari "sunyi" (data tidak ada vs data rendah).
