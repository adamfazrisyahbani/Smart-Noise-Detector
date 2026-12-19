---
name: cnms-guardrails
description: Aturan wajib proyek Campus Noise Monitoring System (CNMS). Gunakan setiap kali menulis kode, UI, dokumen, atau laporan yang menyebut angka dB, akurasi, ambang batas, privasi audio, atau data simulasi.
---

# CNMS Guardrails

## Tujuan
Mencegah klaim teknis yang tidak terbukti dan menjaga privasi.

## Aturan
1. Bedakan: (a) deteksi suara, (b) estimasi tingkat suara, (c) pengukuran terkalibrasi. MVP hanya (b).
2. Setiap angka dB di UI/dokumen berlabel "estimasi" plus status kalibrasi perangkat.
3. Jangan menulis "akurat", "sesuai standar", atau "patuh regulasi" tanpa bukti uji terdokumentasi.
4. Konversi ke dB wajib memakai calibration_offset_db per perangkat. Jangan hardcode rumus tegangan-ke-dB.
5. Perangkat tidak pernah mengirim atau menyimpan audio mentah. Hanya agregat (Leq, Lmax, Lmin).
6. Semua data simulasi: is_simulated=true dan badge "DATA DUMMY".
7. Ambang batas = konfigurasi per zona, bukan satu angka global. Nilai awal ditandai TODO-VERIFY.
   KepMenLH 48/1996 mengatur kebisingan lingkungan kawasan, bukan otomatis batas di dalam ruang.
8. Jika tidak yakin pada datasheet/standar/koefisien, tulis TODO-VERIFY dan jangan menebak.
9. Secret (Wi-Fi, kredensial MQTT, JWT) tidak boleh masuk repo. Sediakan file *.example.

## Jangan
- Menyalin klaim akurasi dari jurnal tanpa memeriksa datanya.
- Menambah fitur di luar daftar MVP (catat di docs/ROADMAP.md).
