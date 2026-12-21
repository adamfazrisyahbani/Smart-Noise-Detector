# Asset References — Smart Campus Noise Monitoring System (CNMS)

Daftar sumber fakta, aset visual, diagram, dan kelengkapan bahan yang dirujuk untuk penyusunan `Project_Pitch_Deck.pptx`.

---

## 1. Aset Visual & Screenshot Aktual yang Tersedia

| Jenis Aset | Lokasi / Sumber | Status Ketersediaan | Penggunaan di Presentasi |
|---|---|---|---|
| **Screenshot Halaman Login Dashboard (`localhost:3000`)** | Artefak unggahan pengguna: `C:\Users\LENOVO\.gemini\antigravity\brain\ec6c80a6-c4f6-4141-92fc-2f792429aff5\.user_uploaded\media_1796653487908_1834e92d.jpg` | **Tersedia** | Slide 6 (UI Showcase halaman Login CNMS MVP). |
| **Model 3D Biner Perangkat (`.glb`)** | `c:\Users\LENOVO\Smart-Noise-Detector\dashboard\assets\models\cnms-device.glb` (`1.264.712` byte, `117` mesh, `9` sub-rakitan) | **Tersedia (file `.glb`)** | Referensi aset 3D interaktif; untuk ditampilkan di slide PowerPoint sebagai gambar statis, perlu *render/screenshot* PNG dari `/product-3d-viewer/` atau *render* ilustratif vektor/orthographic dari definisi koordinat `build_device_glb.mjs`. |
| **Screenshot 7 Halaman Dalam Dashboard & Viewer 3D di Browser** | — | **Belum tersedia** (Chrome DevTools remote debugging belum aktif saat verifikasi) | Ditandai jujur sebagai *Belum tersedia*; dapat ditambahkan dengan mengambil tangkapan layar dari `http://localhost:3000` & `http://localhost:3000/product-3d-viewer/`. |

---

## 2. Sumber Diagram & Data Teknis (Verified from Code/Docs)

| Elemen Presentasi | Sumber Kebenaran di Workspace | Keterangan |
|---|---|---|
| **Ringkasan Sistem & Guardrails** | `README.md`, `.agent/skills/cnms-guardrails/SKILL.md`, `.agent/skills/dashboard-ui-standards/SKILL.md` | Sumber aturan label `estimasi`, `DATA DUMMY`, larangan klaim `"akurat"`/`"sesuai standar"`, dan privasi zero-audio. |
| **Diagram Arsitektur & ERD 7 Tabel** | `docs/ARSITEKTUR.md`, `backend/app/db/models.py`, `backend/alembic/versions/0001_initial_schema.py` | Sumber relasi `locations`, `zones`, `devices`, `measurements`, `alerts`, `users`, `maintenance_logs` beserta `UNIQUE (device_id, seq)`. |
| **Kontrak MQTT Payload v1 & Validasi** | `docs/PAYLOAD.md`, `backend/app/schemas/payload.py`, `backend/app/services/ingest.py` | Sumber topik `cnms/v1/{device_id}/measurement|status`, batas `20.0–120.0 dBA`, `lmin <= leq <= lmax`, dan alur idempotensi. |
| **Logika Alert Engine & Simulasi** | `backend/app/services/alerts.py`, `simulator/simulator/scenarios.py`, `simulator/virtual_node.py`, `docs/SIMULASI_HARDWARE.md` | Sumber aturan `threshold_exceeded` (N menit + cooldown), `device_offline`, `sensor_frozen`, dan cermin DSP 48 kHz. |
| **Desain Fisik 3D & Komponen Terpilih vs Usulan** | `docs/DESAIN_FISIK_3D.md`, `dashboard/src/viewer3d/componentsMetadata.js`, `dashboard/scripts/build_device_glb.mjs` | Sumber dimensi datasheet (`INMP441 14×14 mm`, `ESP32 27.9×54.4 mm`) vs dimensi estimasi konsep casing (`~86.8×120.9×47.5 mm`), serta Indoor vs Outdoor. |
| **Bukti Hasil Pengujian & Target Belum Terbukti** | `docs/VERIFIKASI_JALAN.md`, `docs/KLAIM_vs_TARGET.md`, `docs/TEST_PLAN.md`, `docs/KALIBRASI.md`, `dashboard/tests/viewer3d.test.mjs` | Sumber hasil uji lulus aktual (`14 + 19 + 10 + 3 + 3 = 49` tes otomatis across suites) serta daftar hal yang belum diuji (`pio`, hardware fisik, SLM nyata). |
| **Orkestrasi Docker & Endpoints API** | `infra/docker-compose.yml`, `dashboard/nginx.conf`, `backend/app/main.py`, `backend/app/routers/*.py` | Sumber konfigurasi 6 container, port (`1883`, `5432`, `8000`, `3000`), dan seluruh endpoint REST API. |
| **Roadmap Pengembangan Lanjutan** | `docs/ROADMAP.md` | Sumber rencana fitur lanjutan di luar MVP (noise map, TimescaleDB, LoRaWAN, baterai/solar, MQTT TLS, `boot_id`, OTA). |
