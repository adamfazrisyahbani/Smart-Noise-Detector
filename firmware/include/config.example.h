#pragma once

// ============================================================================
// Templat konfigurasi firmware CNMS.
// Salin file ini menjadi "firmware/include/config.h" dan isi nilainya.
// JANGAN PERNAH meng-commit "config.h" ke Git (sudah dikecualikan .gitignore).
// ============================================================================

// --- Kredensial Wi-Fi ---
#define CNMS_WIFI_SSID       "NAMA_WIFI_KAMPUS"
#define CNMS_WIFI_PASSWORD   "CHANGE_ME_WIFI_PASSWORD"

// --- Broker MQTT ---
#define CNMS_MQTT_HOST       "192.168.1.100"
#define CNMS_MQTT_PORT       1883
// Set 1 untuk mengaktifkan MQTT over TLS (mis. port 8883) dan isi CA cert di bawah
#define CNMS_MQTT_USE_TLS    0
#define CNMS_MQTT_USERNAME   ""
#define CNMS_MQTT_PASSWORD   ""

// Opsional: sertifikat Root CA PEM bila CNMS_MQTT_USE_TLS = 1
static const char CNMS_MQTT_CA_CERT[] = R"EOF(
-----BEGIN CERTIFICATE-----
TODO_ISI_SERTIFIKAT_CA_JIKA_MEMAKAI_TLS
-----END CERTIFICATE-----
)EOF";

// --- Identitas & Kalibrasi Perangkat ---
#define CNMS_DEVICE_ID             "cnms-esp32-01"
#define CNMS_FIRMWARE_VERSION      "0.1.0"
#define CNMS_MQTT_TOPIC_PREFIX     "cnms/v1"

// Parameter kalibrasi per perangkat (JANGAN hardcode rumus tegangan-ke-dB).
// TODO-VERIFY: 120.0f adalah baseline nominal datasheet INMP441 (sensitivitas -26 dBFS @ 94 dB SPL
// -> 94 - (-26) = 120.0 dB), BUKAN hasil kalibrasi nyata. Wajib dikalibrasi ulang dengan SLM.
#define CNMS_CALIBRATION_OFFSET_DB 120.0f
#define CNMS_CALIBRATION_STATUS    "uncalibrated"

// --- Pin I2S ESP32 -> INMP441 ---
// TODO-VERIFY: Sesuaikan GPIO dengan wiring board ESP32 devkit Anda.
// Pada INMP441: hubungkan L/R ke GND untuk channel Left (kiri), VDD ke 3.3V.
#define CNMS_I2S_SCK_PIN           26
#define CNMS_I2S_WS_PIN            25
#define CNMS_I2S_SD_PIN            33

// --- Parameter Sampling & Pengiriman ---
// Sample rate 48 kHz dipilih agar frekuensi uji 10 kHz terjaga dari aliasing & warping IIR.
#define CNMS_SAMPLE_RATE_HZ        48000
#define CNMS_WINDOW_SECONDS        1
#define CNMS_REPORT_INTERVAL_S     60

// --- Sinkronisasi Waktu NTP ---
#define CNMS_NTP_SERVER_1          "pool.ntp.org"
#define CNMS_NTP_SERVER_2          "time.google.com"
