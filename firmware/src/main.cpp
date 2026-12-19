#include <Arduino.h>
#include <ArduinoJson.h>
#include <LittleFS.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <driver/i2s.h>
#include <esp_task_wdt.h>
#include <time.h>

#if __has_include("config.h")
#include "config.h"
#else
#error "File include/config.h tidak ditemukan. Salin include/config.example.h menjadi include/config.h terlebih dahulu."
#endif

#include "cnms_dsp.h"

namespace {

constexpr i2s_port_t kI2sPort = I2S_NUM_0;
constexpr size_t kI2sReadSamples = 512;
constexpr uint32_t kWatchdogTimeoutSec = 30;
constexpr uint32_t kMaxOfflineRecords = 720;  // Maks 12 jam untuk interval 60 detik
constexpr time_t kMinValidEpochUtc = 1700000000;  // Ambang awal validasi sinkronisasi NTP

const char* kSeqFilePath = "/seq.bin";
const char* kQueueFilePath = "/queue.bin";

#if CNMS_MQTT_USE_TLS
WiFiClientSecure g_net_client;
#else
WiFiClient g_net_client;
#endif
PubSubClient g_mqtt(g_net_client);

cnms::NoiseAggregator g_aggregator(
    CNMS_SAMPLE_RATE_HZ,
    CNMS_WINDOW_SECONDS,
    CNMS_REPORT_INTERVAL_S,
    CNMS_CALIBRATION_OFFSET_DB);

int32_t g_i2s_buffer[kI2sReadSamples];
uint32_t g_next_seq = 1;
unsigned long g_last_wifi_attempt_ms = 0;
unsigned long g_last_mqtt_attempt_ms = 0;

struct QueueHeader {
  uint32_t magic;
  uint32_t head;
  uint32_t count;
};

constexpr uint32_t kQueueMagic = 0x434E4D53;  // 'CNMS'

uint32_t LoadPersistentSeq() {
  if (!LittleFS.exists(kSeqFilePath)) return 1;
  File f = LittleFS.open(kSeqFilePath, "r");
  if (!f) return 1;
  uint32_t val = 1;
  if (f.read(reinterpret_cast<uint8_t*>(&val), sizeof(val)) != sizeof(val) || val == 0) {
    val = 1;
  }
  f.close();
  return val;
}

void SavePersistentSeq(uint32_t seq_val) {
  File f = LittleFS.open(kSeqFilePath, "w");
  if (!f) return;
  f.write(reinterpret_cast<const uint8_t*>(&seq_val), sizeof(seq_val));
  f.close();
}

QueueHeader LoadQueueHeader() {
  QueueHeader hdr{kQueueMagic, 0, 0};
  if (!LittleFS.exists(kQueueFilePath)) return hdr;
  File f = LittleFS.open(kQueueFilePath, "r");
  if (!f) return hdr;
  if (f.read(reinterpret_cast<uint8_t*>(&hdr), sizeof(hdr)) != sizeof(hdr) ||
      hdr.magic != kQueueMagic || hdr.head >= kMaxOfflineRecords ||
      hdr.count > kMaxOfflineRecords) {
    hdr = {kQueueMagic, 0, 0};
  }
  f.close();
  return hdr;
}

bool PushOfflineRecordToFlash(const cnms::OfflineRecord& rec) {
  QueueHeader hdr = LoadQueueHeader();
  const char* mode = LittleFS.exists(kQueueFilePath) ? "r+" : "w+";
  File f = LittleFS.open(kQueueFilePath, mode);
  if (!f) return false;

  if (hdr.count == kMaxOfflineRecords) {
    // Ring buffer penuh: timpa record paling lama (FIFO bounded)
    hdr.head = (hdr.head + 1) % kMaxOfflineRecords;
    hdr.count--;
  }
  const uint32_t tail = (hdr.head + hdr.count) % kMaxOfflineRecords;
  const size_t offset = sizeof(QueueHeader) + static_cast<size_t>(tail) * sizeof(cnms::OfflineRecord);

  f.seek(offset, SeekSet);
  f.write(reinterpret_cast<const uint8_t*>(&rec), sizeof(rec));
  hdr.count++;

  f.seek(0, SeekSet);
  f.write(reinterpret_cast<const uint8_t*>(&hdr), sizeof(hdr));
  f.close();
  return true;
}

bool PeekOfflineRecordFromFlash(cnms::OfflineRecord& out_rec, QueueHeader& out_hdr) {
  out_hdr = LoadQueueHeader();
  if (out_hdr.count == 0) return false;

  File f = LittleFS.open(kQueueFilePath, "r");
  if (!f) return false;
  const size_t offset =
      sizeof(QueueHeader) + static_cast<size_t>(out_hdr.head) * sizeof(cnms::OfflineRecord);
  f.seek(offset, SeekSet);
  const size_t read_bytes = f.read(reinterpret_cast<uint8_t*>(&out_rec), sizeof(out_rec));
  f.close();
  return read_bytes == sizeof(out_rec);
}

void PopOfflineRecordFromFlash() {
  QueueHeader hdr = LoadQueueHeader();
  if (hdr.count == 0) return;

  File f = LittleFS.open(kQueueFilePath, "r+");
  if (!f) return;
  hdr.head = (hdr.head + 1) % kMaxOfflineRecords;
  hdr.count--;
  f.seek(0, SeekSet);
  f.write(reinterpret_cast<const uint8_t*>(&hdr), sizeof(hdr));
  f.close();
}

void FormatIso8601Utc(time_t epoch_sec, char* out_buf, size_t buf_len) {
  struct tm tm_utc;
  gmtime_r(&epoch_sec, &tm_utc);
  strftime(out_buf, buf_len, "%Y-%m-%dT%H:%M:%SZ", &tm_utc);
}

bool PublishMeasurementRecord(const cnms::OfflineRecord& rec) {
  if (!g_mqtt.connected()) return false;

  char ts_iso[32];
  FormatIso8601Utc(static_cast<time_t>(rec.epoch_utc), ts_iso, sizeof(ts_iso));

  JsonDocument doc;
  doc["schema_version"] = 1;
  doc["device_id"] = CNMS_DEVICE_ID;
  doc["seq"] = rec.seq;
  doc["ts_utc"] = ts_iso;
  doc["interval_s"] = rec.interval_s;
  doc["leq_dba_est"] = roundf(rec.leq_dba_est * 100.0f) / 100.0f;
  doc["lmax_dba_est"] = roundf(rec.lmax_dba_est * 100.0f) / 100.0f;
  doc["lmin_dba_est"] = roundf(rec.lmin_dba_est * 100.0f) / 100.0f;
  doc["calibration_status"] = CNMS_CALIBRATION_STATUS;
  doc["rssi"] = rec.rssi;
  doc["uptime_s"] = rec.uptime_s;
  doc["firmware_version"] = CNMS_FIRMWARE_VERSION;
  doc["is_simulated"] = false;

  char payload[512];
  const size_t len = serializeJson(doc, payload, sizeof(payload));
  if (len == 0 || len >= sizeof(payload)) return false;

  char topic[128];
  snprintf(topic, sizeof(topic), "%s/%s/measurement", CNMS_MQTT_TOPIC_PREFIX, CNMS_DEVICE_ID);
  return g_mqtt.publish(topic, payload, false);
}

void FlushOfflineQueue() {
  if (!g_mqtt.connected()) return;
  cnms::OfflineRecord rec{};
  QueueHeader hdr{};
  // Kirim maksimal 5 paket per loop agar I2S sampling tidak terhambat lama
  for (int i = 0; i < 5; i++) {
    if (!PeekOfflineRecordFromFlash(rec, hdr)) break;
    if (!PublishMeasurementRecord(rec)) break;
    PopOfflineRecordFromFlash();
    esp_task_wdt_reset();
  }
}

void EnsureWifiAndMqtt() {
  const unsigned long now_ms = millis();
  if (WiFi.status() != WL_CONNECTED) {
    if (now_ms - g_last_wifi_attempt_ms >= 10000) {
      g_last_wifi_attempt_ms = now_ms;
      WiFi.begin(CNMS_WIFI_SSID, CNMS_WIFI_PASSWORD);
    }
    return;
  }

  if (!g_mqtt.connected() && (now_ms - g_last_mqtt_attempt_ms >= 5000)) {
    g_last_mqtt_attempt_ms = now_ms;
    char status_topic[128];
    snprintf(status_topic, sizeof(status_topic), "%s/%s/status", CNMS_MQTT_TOPIC_PREFIX, CNMS_DEVICE_ID);

    bool connected = false;
    if (strlen(CNMS_MQTT_USERNAME) > 0) {
      connected = g_mqtt.connect(
          CNMS_DEVICE_ID,
          CNMS_MQTT_USERNAME,
          CNMS_MQTT_PASSWORD,
          status_topic,
          1,
          true,
          "offline");
    } else {
      connected = g_mqtt.connect(
          CNMS_DEVICE_ID,
          status_topic,
          1,
          true,
          "offline");
    }

    if (connected) {
      g_mqtt.publish(status_topic, "online", true);
    }
  }
}

void InitI2sMicrophone() {
  // TODO-VERIFY: Konfigurasi INMP441 (24-bit dalam slot 32-bit, channel Left saat L/R=GND).
  i2s_config_t i2s_cfg = {
      .mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_RX),
      .sample_rate = CNMS_SAMPLE_RATE_HZ,
      .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,
      .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
      .communication_format = I2S_COMM_FORMAT_STAND_I2S,
      .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
      .dma_buf_count = 8,
      .dma_buf_len = 512,
      .use_apll = false,
      .tx_desc_auto_clear = false,
      .fixed_mclk = 0,
  };

  i2s_pin_config_t pin_cfg = {
      .bck_io_num = CNMS_I2S_SCK_PIN,
      .ws_io_num = CNMS_I2S_WS_PIN,
      .data_out_num = I2S_PIN_NO_CHANGE,
      .data_in_num = CNMS_I2S_SD_PIN,
  };

  i2s_driver_install(kI2sPort, &i2s_cfg, 0, nullptr);
  i2s_set_pin(kI2sPort, &pin_cfg);
  i2s_zero_dma_buffer(kI2sPort);
}

}  // namespace

void setup() {
  Serial.begin(115200);
  esp_task_wdt_init(kWatchdogTimeoutSec, true);
  esp_task_wdt_add(nullptr);

  if (!LittleFS.begin(true)) {
    Serial.println("[CNMS] Gagal mount LittleFS.");
  } else {
    g_next_seq = LoadPersistentSeq();
  }

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(CNMS_WIFI_SSID, CNMS_WIFI_PASSWORD);
  configTime(0, 0, CNMS_NTP_SERVER_1, CNMS_NTP_SERVER_2);

#if CNMS_MQTT_USE_TLS
  g_net_client.setCACert(CNMS_MQTT_CA_CERT);
#endif
  g_mqtt.setServer(CNMS_MQTT_HOST, CNMS_MQTT_PORT);
  g_mqtt.setBufferSize(512);

  InitI2sMicrophone();
  Serial.println("[CNMS] Node firmware siap (estimasi tingkat suara, tanpa audio mentah).");
}

void loop() {
  esp_task_wdt_reset();
  EnsureWifiAndMqtt();
  g_mqtt.loop();
  FlushOfflineQueue();

  size_t bytes_read = 0;
  const esp_err_t err = i2s_read(
      kI2sPort,
      g_i2s_buffer,
      sizeof(g_i2s_buffer),
      &bytes_read,
      pdMS_TO_TICKS(100));

  if (err != ESP_OK || bytes_read == 0) {
    return;
  }

  const size_t sample_count = bytes_read / sizeof(int32_t);
  for (size_t i = 0; i < sample_count; i++) {
    const float sample_norm = cnms::ConvertI2s24In32ToFloat(g_i2s_buffer[i]);
    const cnms::AggregatedReport report = g_aggregator.PushSample(sample_norm);

    if (report.ready) {
      const time_t now_utc = time(nullptr);
      if (now_utc < kMinValidEpochUtc) {
        Serial.println("[CNMS] Waktu NTP belum sinkron; interval dilewati.");
        continue;
      }

      cnms::OfflineRecord rec{};
      rec.seq = g_next_seq++;
      rec.epoch_utc = static_cast<int64_t>(now_utc);
      rec.interval_s = report.interval_s;
      rec.leq_dba_est = report.leq_dba_est;
      rec.lmax_dba_est = report.lmax_dba_est;
      rec.lmin_dba_est = report.lmin_dba_est;
      rec.rssi = (WiFi.status() == WL_CONNECTED) ? WiFi.RSSI() : -120;
      rec.uptime_s = static_cast<uint32_t>(millis() / 1000UL);

      SavePersistentSeq(g_next_seq);

      if (!PublishMeasurementRecord(rec)) {
        PushOfflineRecordToFlash(rec);
        Serial.printf("[CNMS] Offline: seq=%lu disimpan ke LittleFS.\n",
                      static_cast<unsigned long>(rec.seq));
      } else {
        Serial.printf("[CNMS] Terkirim seq=%lu Leq=%.2f dBA (estimasi)\n",
                      static_cast<unsigned long>(rec.seq), rec.leq_dba_est);
      }
    }
  }
}
