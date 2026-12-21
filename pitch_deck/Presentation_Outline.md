# Presentation Outline — Smart Campus Noise Monitoring System (CNMS)

- **Target File Output:** `Project_Pitch_Deck.pptx` (16:9 widescreen, 15 slide)
- **Pendekatan Desain (Anti-Slop):** Layout editorial bervariasi (split asimetris, spektrum 3 tingkat, diagram alur vektor, tabel kompak, matriks jujur vs target, timeline roadmap), hierarki tipografi tegas, palet warna terbatas dan konsisten (Navy `#0F172A`, Slate `#334155`, Cobalt `#1D4ED8`, Emerald `#059669` untuk komponen/status terbukti, Amber `#D97706` untuk `TODO-VERIFY`/usulan, latar bersih `#F8FAFC`), tanpa card repetitif atau dekorasi hiasan.

---

### SECTION 1 — BUSINESS CONTEXT & PROBLEM (WHY)

1. **Slide 1 — Cover: Smart Campus Noise Monitoring System (CNMS)**
   - *Pesan Utama:* Sistem pemantauan estimasi kebisingan kampus berbasis IoT yang mengutamakan privasi, kejujuran kalibrasi, dan kesiapan arsitektur.
   - *Layout:* Split cover gelap/terang — blok judul kiri + ringkasan identitas proyek & disclaimer MVP (*estimasi, non-sertifikasi*), kanan visual konsep produk 3D (`cnms-device.glb`) / badge arsitektur.
   - *Speaker Notes:* Perkenalkan nama proyek, penulis (Adam Fazri Syahabani), dan penekanan sejak awal bahwa MVP ini fokus pada estimasi tingkat suara yang jujur dan menjaga privasi.

2. **Slide 2 — Latar Belakang & Pain Points Kampus**
   - *Pesan Utama:* Mengukur kebisingan kampus secara manual tidak skalabel, sementara merekam suara mentah melanggar privasi.
   - *Layout:* Dua zona kontras: Kiri 3 *pain point* utama (*pengukuran sesaat tanpa histori*, *sulit bedakan lonjakan sesaat vs gangguan lama*, *risiko privasi rekaman suara*), Kanan skenario "Sebelum Sistem" vs kebutuhan pemantauan kontinu per zona.
   - *Speaker Notes:* Jelaskan mengapa perpustakaan, ruang kelas, dan kantin membutuhkan pemantauan berbeda dan tidak bisa hanya diukur sesekali dengan alat genggam.

3. **Slide 3 — Target Pengguna & Tujuan Pengembangan**
   - *Pesan Utama:* Sistem melayani tiga kelompok pengguna dengan hak akses dan antarmuka yang dipisahkan jelas.
   - *Layout:* Tabel/strip persona horizontal tidak simetris untuk **Admin Kampus**, **Viewer / Staf**, dan **Stakeholder / Penguji** lengkap dengan hak akses RBAC aktual (`/auth/login`, `admin` vs `viewer`, `/product-3d-viewer/`).
   - *Speaker Notes:* Tekankan pemisahan tanggung jawab: admin mengelola kalibrasi dan ambang batas, viewer memantau operasional, stakeholder meninjau konsep fisik alat.

---

### SECTION 2 — SCOPE & USER EXPERIENCE (WHAT)

4. **Slide 4 — Ruang Lingkup MVP & Aturan Kejujuran (`cnms-guardrails`)**
   - *Pesan Utama:* CNMS MVP berada di tingkat *estimasi tingkat suara* dan secara ketat melarang penyimpanan audio mentah.
   - *Layout:* Diagram spektrum 3 tingkatan (*Deteksi Suara* → ***Estimasi Tingkat Suara [Posisi CNMS MVP]*** → *Pengukuran Terkalibrasi*) + 4 prinsip guardrail di bagian bawah.
   - *Speaker Notes:* Bagian paling krusial untuk menjawab pertanyaan penguji: jelaskan perbedaan antara angka estimasi dan pengukuran terkalibrasi SLM serta jaminan privasi zero-audio.

5. **Slide 5 — Fitur Terimplementasi vs Rencana Masa Depan**
   - *Pesan Utama:* Seluruh jalur inti IoT sudah dibangun pada MVP, sedangkan fitur lanjutan dikunci terpisah di Roadmap.
   - *Layout:* Matriks 2-kolom tegas: **Sudah Diimplementasikan (MVP)** (7 halaman dashboard, viewer 3D, backend ingest + alert engine, virtual node & simulator, analisis SLM) vs **Belum Tersedia / Roadmap** (noise map lantai, ekspor PDF terjadwal, TimescaleDB, LoRaWAN, OTA, TLS MQTT).
   - *Speaker Notes:* Menunjukkan kedisiplinan manajemen lingkup agar tidak overclaim.

6. **Slide 6 — Alur Pengguna & Antarmuka Website**
   - *Pesan Utama:* Antarmuka dirancang agar operator langsung membedakan data simulasi, status offline, dan kondisi ruangan sunyi.
   - *Layout:* Flowchart horizontal 5 langkah (*Login JWT → Overview Lokasi → Live Monitoring 5s → Detail Perangkat & Kalibrasi Admin → Zona & Preview 3D*) disandingkan dengan **screenshot aktual halaman Login (`localhost:3000`)** serta catatan ketersediaan screenshot halaman dalam.
   - *Speaker Notes:* Jelaskan peran tiap halaman dan tunjukkan screenshot halaman login aktual yang sudah berjalan di port 3000.

---

### SECTION 3 — SYSTEM ARCHITECTURE & TECHNICAL DESIGN (HOW)

7. **Slide 7 — Arsitektur Sistem End-to-End**
   - *Pesan Utama:* Arsitektur memisahkan pengumpulan data sensor asinkron (MQTT) dari penyajian dashboard (REST API).
   - *Layout:* Diagram blok aliran data aktual sesuai `docs/ARSITEKTUR.md`: `ESP32 / Virtual Node (DSP 48 kHz)` → `Mosquitto (:1883)` → `FastAPI Worker & REST (:8000)` ↔ `PostgreSQL 16 (:5432)` → `Nginx Proxy & Web + Three.js (:3000)`.
   - *Speaker Notes:* Jelaskan mengapa jalur MQTT dan HTTP dipisah agar lonjakan pesan sensor tidak membekukan dashboard web.

8. **Slide 8 — Desain Perangkat Keras & Prototype Fisik 3D**
   - *Pesan Utama:* Prototype 3D memisahkan komponen terpilih proyek (`ESP32-DevKitC V4`, `INMP441`) dari komponen casing/PCB usulan.
   - *Layout:* Callout perbandingan dua kolom: sisi kiri komponen terpilih beserta ukuran datasheet (`INMP441 14×14 mm`, `ESP32 27.9×54.4 mm`, pin I2S `GPIO26/25/33 TODO-VERIFY`), sisi kanan komponen usulan placeholder (`Carrier PCB`, `Modul 5V`, `Casing ~86.8×120.9×47.5 mm`) + tabel ringkas perbedaan **Indoor (Model 3D)** vs **Outdoor (Belum Diuji IP)**.
   - *Speaker Notes:* Jelaskan prinsip akustik penempatan INMP441 di ruang atas jauh dari panas ESP32 dan keterbatasan desain konseptual.

9. **Slide 9 — Technology Stack & Rasional Teknis**
   - *Pesan Utama:* Setiap teknologi dipilih agar ringan, satu ekosistem bahasa (Python), dan bebas ketergantungan *build tool* rumit.
   - *Layout:* Tabel 4 lapis (`Firmware/DSP`, `Broker IoT`, `Backend & DB`, `Frontend, 3D & Docker`) dengan kolom *Teknologi Aktual* dan *Alasan Teknis*.
   - *Speaker Notes:* Tekankan alasan praktis: Python menyatukan backend-simulator-kalibrasi, sedangkan vanilla ES Modules + Three.js offline membuat dashboard cepat dan mudah dipelihara.

10. **Slide 10 — Struktur Database & Entity Relationship Diagram (ERD)**
    - *Pesan Utama:* Skema 7 tabel PostgreSQL dirancang untuk ketahanan data *time-series* dan jejak audit kalibrasi.
    - *Layout:* Diagram ERD relasional bersih (`locations` 1:N `zones` 1:N `devices` 1:N `measurements` / `alerts` / `maintenance_logs`, plus `users` 1:N `maintenance_logs`) + highlight constraint `UNIQUE (device_id, seq)` dan migrasi `Alembic 0001_initial_schema.py`.
    - *Speaker Notes:* Jelaskan fungsi kunci unik `(device_id, seq)` untuk mencegah baris ganda dan peran `maintenance_logs` untuk mencatat riwayat perubahan offset dB.

11. **Slide 11 — Mekanisme Keamanan, Validasi, & Ketahanan Jaringan**
    - *Pesan Utama:* Perlindungan berlapis mulai dari node hingga database, disertai pengakuan jujur celah menuju produksi.
    - *Layout:* Diagram pipeline 4 gerbang (*Node LittleFS 720-record + .env/config.h terpisah* → *Validasi Pydantic 20–120 dBA & lmin<=leq<=lmax* → *PostgreSQL Idempoten* → *bcrypt + PyJWT RBAC*) + catatan transparan bahwa MQTT TLS/auth masih masuk Roadmap.
    - *Speaker Notes:* Jelaskan mekanisme *offline recovery* saat Wi-Fi mati dan pembatasan akses `401`/`403` pada API.

---

### SECTION 4 — IMPLEMENTATION & VALIDATION (PROOF)

12. **Slide 12 — Implementasi Logika Alert & Simulasi Tanpa Hardware**
    - *Pesan Utama:* Simulator dan `virtual_node.py` menguji skenario kebisingan nyata tanpa menunggu hardware fisik selesai dirakit.
    - *Layout:* Matriks logika 3 jenis alert (`threshold_exceeded` >= N menit + cooldown, `device_offline` via timeout/LWT, `sensor_frozen` 5 sampel identik) + diagram alur `virtual_node.py` yang mencerminkan koefisien DSP `cnms_dsp.h` dengan badge `DATA DUMMY`.
    - *Speaker Notes:* Jelaskan mengapa lonjakan suara 1 menit sengaja tidak memicu alert agar tidak terjadi *false alarm* dari suara pintu terbanting atau orang lewat.

13. **Slide 13 — Hasil Pengujian Otomatis & Verifikasi Stack Docker**
    - *Pesan Utama:* Seluruh test suite otomatis (49 tes lintas 5 modul) dan stack 6 container Docker terbukti berjalan lokal.
    - *Layout:* Tabel hasil uji terverifikasi (`Backend pytest: 14 passed`, `Simulator + Virtual Node pytest: 19 passed`, `Dashboard + 3D node --test: 10 passed`, `Firmware DSP pytest: 3 passed`, `Tools SLM pytest: 3 passed`, plus `6 container Docker healthy` & `GLTFLoader` parsing `cnms-device.glb` `117 meshes`).
    - *Speaker Notes:* Pastikan menyebut bahwa angka tes berasal dari eksekusi aktual di mesin Windows uji, bukan angka perkiraan.

14. **Slide 14 — Audit Kejujuran: Terbukti vs Belum Terbukti**
    - *Pesan Utama:* Keberhasilan simulasi dan software tidak menggantikan kebutuhan uji hardware fisik dan kalibrasi SLM.
    - *Layout:* Tabel dua sisi (*Terbukti Secara Otomatis & Docker Lokal* vs *Belum Tersedia / Wajib Uji Lanjutan*): kompilasi `pio` ESP32, wiring fisik INMP441, kalibrasi SLM (`|bias| <= 2,0 dB`, `MAE <= 2,5 dB` masih target), uji browser Chrome interaktif seluruh 7 halaman, dan *burn-in* 24–72 jam.
    - *Speaker Notes:* Slide ini membangun kredibilitas tinggi di hadapan penguji teknis karena memisahkan tegas pembuktian software dari target akurasi lapangan.

---

### SECTION 5 — IMPACT & FUTURE DEVELOPMENT (IMPACT)

15. **Slide 15 — Dampak, Kendala Nyata, Solusi, & Roadmap Pengembangan**
    - *Pesan Utama:* Fondasi sistem sudah siap pakai untuk tahap validasi fisik dan skala kampus lebih luas.
    - *Layout:* Tiga blok terstruktur: **Before vs After** (manual sesaat → terpantau kontinu & aman privasi), **Kendala & Solusi Nyata Saat Pengembangan** (penanganan duplikasi `seq` saat restart, `.dockerignore` `.venv` Windows, logger Alembic), dan **Roadmap 3 Fase** (*Jangka Pendek: Hardware ESP32+INMP441 & Kalibrasi SLM* → *Menengah: MQTT TLS & TimescaleDB* → *Lanjutan: Noise Map, LoRaWAN, Solar/Baterai, OTA*).
    - *Speaker Notes:* Tutup presentasi dengan penegasan kesiapan sistem untuk dilanjutkan ke pengadaan/uji lapangan hardware ESP32 dan kalibrasi SLM.
