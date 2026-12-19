---
name: mqtt-payload-contract
description: Kontrak payload JSON MQTT antara firmware ESP32, backend, dan simulator CNMS. Gunakan saat membuat atau mengubah pengirim, penerima, validasi, atau skema database pengukuran.
---

# Kontrak Payload

## Instruksi
1. Baca references/payload-v1.md sebelum menulis kode yang menyentuh payload.
2. Jika field berubah: ubah referensi dulu, naikkan schema_version, lalu ubah firmware, backend, simulator, dan test bersamaan.
3. Backend memvalidasi (Pydantic) dan menyimpan idempoten berdasarkan (device_id, seq).
4. Tolak nilai tidak wajar dan catat alasannya. Jangan membuang diam-diam.
