---
name: acoustic-calibration-analysis
description: Analisis perbandingan alat CNMS terhadap sound level meter (SLM) pembanding dan prosedur kalibrasi. Gunakan saat menghitung error, menulis laporan uji akurasi, atau menentukan calibration_offset_db.
---

# Analisis Kalibrasi

## Instruksi
1. Jalankan scripts/compare_to_slm.py (CSV kolom: slm_db, device_db; opsional: condition).
2. Laporkan: bias (dB), MAE, RMSE, korelasi, jumlah sampel, rentang uji.
3. JANGAN memakai "persen selisih" pada skala dB. Gunakan selisih dalam dB.
4. calibration_offset_db = -bias pada kondisi acuan. Uji ulang di kondisi lain (jarak, sumber, ruangan) sebelum mengklaim apa pun.
5. Catat noise floor, batas atas (clipping), dan rentang linear.
6. Cantumkan toleransi SLM pembanding sebagai bagian ketidakpastian.
7. Hasil tetap "estimasi" sampai divalidasi.

## Jangan
- Menyimpulkan "lebih akurat" dari dua kondisi uji berbeda ruangan atau sumber suara.
- Membuang titik data jelek tanpa alasan tertulis.
