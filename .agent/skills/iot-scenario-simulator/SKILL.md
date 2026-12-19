---
name: iot-scenario-simulator
description: Simulator Python yang menerbitkan data dummy ke MQTT untuk skenario CNMS (normal, lonjakan, bising lama, internet putus, sensor beku, perangkat kembali online). Gunakan saat membuat atau menjalankan simulasi dan uji integrasi.
---

# Simulator Skenario

## Instruksi
1. Simulasikan 3-5 perangkat virtual dengan payload sesuai mqtt-payload-contract.
2. Semua pesan: is_simulated=true.
3. Skenario wajib: normal; lonjakan sesaat (tidak boleh memicu alert); bising berkepanjangan (harus memicu alert setelah N menit); internet putus lalu data dikirim ulang dengan seq berurutan (tidak boleh ada duplikasi); sensor beku/nilai tidak wajar; perangkat kembali online.
4. Tiap skenario punya hasil yang diharapkan (alert ya/tidak, jumlah baris di database) dan dicek otomatis oleh test.
5. Seed acak harus bisa diatur agar hasil dapat diulang.
