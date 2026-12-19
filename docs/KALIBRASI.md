# Prosedur Kalibrasi Satu Titik & Analisis SLM — CNMS

Dokumen ini menjelaskan langkah kalibrasi satu titik perangkat CNMS (ESP32 + mikrofon MEMS I2S, misalnya INMP441) terhadap *Sound Level Meter* (SLM) pembanding atau kalibrator akustik bila tersedia.

> **Prinsip Wajib (`cnms-guardrails` & `acoustic-calibration-analysis`)**:
> 1. Hasil pengukuran perangkat CNMS tetap berstatus **estimasi** sampai divalidasi lintas kondisi dan terdokumentasi buktinya.
> 2. **Jangan** memakai *"persen selisih"* pada skala logaritmik dB; seluruh perbandingan memakai selisih dalam **dB** (*bias*, *MAE*, *RMSE*) dan korelasi ($r$).
> 3. **Jangan** membuang titik data yang jelek tanpa alasan teknis tertulis (misalnya gangguan suara mendadak non-uji).
> 4. **Jangan** menyimpulkan satu perangkat "lebih akurat" dari dua pengujian yang dilakukan di ruangan atau sumber suara berbeda.

---

## 1. Persiapan & Kondisi Uji Acuan

1. **Alat yang dibutuhkan**:
   - 1 unit node CNMS yang sudah mempublikasikan `leq_dba_est` dengan `CNMS_CALIBRATION_OFFSET_DB = 0.0` (status `uncalibrated`).
   - 1 unit *Sound Level Meter* (SLM) pembanding dengan pembobotan **dBA** (*Fast* atau *Leq* sesuai interval pencatatan). Catat merek, model, nomor seri, dan **toleransi/kelas akurasi SLM** (mis. `±1,5 dB` untuk SLM Kelas 2 — `TODO-VERIFY` dari manual SLM yang digunakan).
   - Sumber suara stabil (misalnya speaker memutar *pink noise* atau nada uji stabil; atau kalibrator akustik 94 dB / 114 dB @ 1 kHz bila tersedia — *catatan*: kalibrator akustik umumnya dibuat untuk kapsul mikrofon silinder 1/2 inci atau 1 inci, sehingga tidak selalu pas pada PCB mikrofon MEMS tanpa adaptor khusus).

2. **Kondisi ruangan & penempatan (`TODO-VERIFY` pada lokasi kampus)**:
   - Pilih ruangan tenang dengan kebisingan latar (*ambient noise*) serendah mungkin dan jauh dari dinding pemantul dekat (`>= 1 m` dari dinding bila memungkinkan).
   - Letakkan mikrofon MEMS CNMS dan mikrofon SLM **berdekatan dan sejajar** (jarak antar-kapsul sekitar **5–10 cm**, mengarah pada sudut yang sama terhadap sumber suara; `TODO-VERIFY`).
   - Atur jarak dari speaker sumber suara sekitar **1,0 m** (`TODO-VERIFY` agar berada di medan suara yang relatif seragam untuk kedua mikrofon).
   - Hindari hembusan angin langsung pada kapsul mikrofon.

3. **Jumlah pengulangan**:
   - Lakukan **kalibrasi satu titik** pada kondisi acuan (misalnya sekitar `65–75 dBA` dengan *pink noise* stabil): catat minimal **15–30 pasangan pembacaan** (`slm_db`, `device_db`) pada jendela waktu yang sama (`TODO-VERIFY`).
   - Setelah `calibration_offset_db` diterapkan, lakukan **uji verifikasi multi-tingkat & multi-kondisi** (misalnya sunyi ruangan ~45 dBA, sedang ~65 dBA, ramai ~80 dBA, dan di ruangan/jarak berbeda) untuk memeriksa apakah penyimpangan tetap konsisten.

---

## 2. Cara Menghitung `calibration_offset_db`

Definisikan selisih per pasangan pembacaan $i = 1 \dots n$ sebagai:

$$e_i = \text{device\_db}_i - \text{slm\_db}_i$$

Dari seluruh pasangan sampel pada kondisi acuan, hitung:
- **Bias (rata-rata selisih bertanda)**: $\text{bias} = \frac{1}{n} \sum_{i=1}^{n} e_i$ (satuan: **dB**)
- **MAE (*Mean Absolute Error*)**: $\text{MAE} = \frac{1}{n} \sum_{i=1}^{n} |e_i|$ (satuan: **dB**)
- **RMSE (*Root Mean Square Error*)**: $\text{RMSE} = \sqrt{\frac{1}{n} \sum_{i=1}^{n} e_i^2}$ (satuan: **dB**)
- **Korelasi Pearson ($r$)**: mengukur seberapa linier perubahan perangkat mengikuti perubahan SLM.

Maka rekomendasi parameter kalibrasi satu titik adalah:

$$\text{calibration\_offset\_db} = -\text{bias}$$

> Gunakan skrip [`tools/compare_to_slm.py`](../tools/compare_to_slm.py) untuk menghitung seluruh metrik di atas secara otomatis dari file CSV (`slm_db,device_db[,condition]`).

### Cara Menerapkan Offset ke Sistem CNMS
1. **Firmware (`firmware/include/config.h`)**:
   Perbarui `CNMS_CALIBRATION_OFFSET_DB` dengan nilai offset hasil perhitungan, ubah `CNMS_CALIBRATION_STATUS` menjadi `"single_point"`, lalu flash ulang firmware (atau catat offset di backend).
2. **Backend API / Dashboard (`admin`)**:
   Perbarui parameter perangkat lewat `PATCH /devices/{id}/calibration` (atau halaman *Perangkat -> Detail* di dashboard) agar database dan `maintenance_logs` mencatat perubahan `calibration_offset_db` serta status `"single_point"` (atau `"validated"` setelah uji multi-kondisi terdokumentasi).
   - *Penting*: Hindari mengoreksi ganda (*double-offsetting*) antara firmware dan laporan analisis; pastikan jelas apakah angka `device_db` pada CSV dihitung saat `CNMS_CALIBRATION_OFFSET_DB = 0.0` (untuk mencari offset baru) atau sesudah offset diterapkan (untuk verifikasi).

---

## 3. Batasan Hasil & Sumber Ketidakpastian

Setiap laporan hasil kalibrasi **wajib** mencantumkan keterbatasan berikut:

1. **Noise Floor (Batas Bawah)**:
   - Mikrofon MEMS dan rangkaian I2S memiliki derau elektronik internal (*self-noise* / *equivalent input noise*). Di lingkungan yang sangat sunyi (mis. di bawah ~30–35 dBA, `TODO-VERIFY` dari pengujian ruang hening), angka `leq_dba_est` akan mendatar di *noise floor* dan tidak lagi mencerminkan kebisingan ruangan.
2. **Clipping / Batas Atas**:
   - Pada tingkat suara sangat keras (mis. mendekati *Acoustic Overload Point* INMP441 atau saturasi full-scale digital `±1.0` I2S, `TODO-VERIFY`), puncak gelombang terpotong (*clipping*) sehingga nilai `leq_dba_est` / `lmax_dba_est` lebih rendah daripada kenyataan.
3. **Rentang Linearitas**:
   - Kalibrasi satu titik hanya menjamin kesesuaian di sekitar titik acuan jika respons mikrofon dan *A-weighting* linier. Di bagian atas (sekitar 10 kHz), filter digital *A-weighting* 48 kHz pada firmware menunjukkan selisih `+0,60 dB` terhadap target desain IEC 61672-1 (`-1,90 dB` vs `-2,5 dB`) pada uji sinus PC karena efek *zero* Nyquist transformasi bilinear.
4. **Ketidakpastian SLM Pembanding**:
   - SLM pembanding sendiri memiliki toleransi bawaan (misalnya `±1,5 dB` untuk SLM Kelas 2, atau `±1,0 dB` untuk Kelas 1 — `TODO-VERIFY` dari sertifikat/manual SLM). Toleransi ini menjadi bagian tak terpisahkan dari ketidakpastian total sistem CNMS.
5. **Status Tetap "Estimasi"**:
   - Sebelum perangkat melewati uji multi-kondisi, uji konsistensi antarunit, dan uji jangka panjang yang terdokumentasi pada `docs/TEST_PLAN.md`, seluruh pembacaan pada dashboard tetap ditampilkan sebagai **estimasi**.
