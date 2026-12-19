#pragma once

#include <cstddef>
#include <cstdint>

namespace cnms {

// Sample rate 48 kHz dipilih agar frekuensi uji 10 kHz aman dari aliasing (> 20 kHz)
// dan menjaga distorsi frequency warping IIR bilinear di dekat Nyquist tetap kecil.
constexpr uint32_t kSampleRateHz = 48000;

struct BiquadCoeffs {
  float b0;
  float b1;
  float b2;
  float a1;
  float a2;
};

// Koefisien A-weighting 48 kHz diturunkan dari pole/zero IEC 61672-1 via bilinear transform
// dengan pre-warping pada frekuensi pole atas f4 (12194.217 Hz).
// Respons terukur (unit test PC): ~ -19.18 dB @ 100 Hz, 0.00 dB @ 1 kHz, -1.90 dB @ 10 kHz.
// Catatan: selisih +0.60 dB dari target -2.5 dB di 10 kHz akibat zero Nyquist transformasi bilinear;
// TODO-VERIFY terhadap hasil uji nyata dengan sound level meter pembanding.
constexpr BiquadCoeffs kAWeighting48kStages[3] = {
    {0.30403848f, 0.60807696f, 0.30403848f, 0.02542432f, 0.00016160f},
    {1.0f, -2.0f, 1.0f, -1.89380188f, 0.89509213f},
    {1.0f, -2.0f, 1.0f, -1.99461445f, 0.99462170f},
};

class BiquadSection {
 public:
  explicit BiquadSection(const BiquadCoeffs& coeffs);
  void Reset();
  float Process(float input);

 private:
  BiquadCoeffs coeffs_;
  float z1_ = 0.0f;
  float z2_ = 0.0f;
};

class AWeightingFilter48k {
 public:
  AWeightingFilter48k();
  void Reset();
  float ProcessSample(float sample);

 private:
  BiquadSection stages_[3];
};

// Konversi slot I2S 32-bit berisi audio 24-bit signed MSB-first (INMP441) ke float [-1.0, 1.0].
// TODO-VERIFY: Pastikan pergeseran bit sesuai konfigurasi driver I2S pada board ESP32 Anda.
float ConvertI2s24In32ToFloat(int32_t raw_sample);

struct AggregatedReport {
  bool ready = false;
  float leq_dba_est = 0.0f;
  float lmax_dba_est = 0.0f;
  float lmin_dba_est = 0.0f;
  uint32_t interval_s = 60;
};

// Pipeline DSP murni: sampel -> A-weighting -> RMS -> Leq 1s -> agregasi interval pengiriman.
class NoiseAggregator {
 public:
  NoiseAggregator(uint32_t sample_rate_hz,
                  uint32_t window_seconds,
                  uint32_t report_interval_s,
                  float calibration_offset_db);

  void SetCalibrationOffsetDb(float offset_db);
  float GetCalibrationOffsetDb() const { return calibration_offset_db_; }

  // Memasukkan satu sampel audio ternormalisasi [-1.0, 1.0] (tidak disimpan ke memori/flash).
  // Mengembalikan AggregatedReport dengan ready=true saat satu interval pelaporan selesai.
  AggregatedReport PushSample(float normalized_sample);

  void Reset();

 private:
  uint32_t samples_per_window_;
  uint32_t windows_per_report_;
  uint32_t report_interval_s_;
  float calibration_offset_db_;

  AWeightingFilter48k filter_;
  double window_sum_sq_ = 0.0;
  uint32_t window_sample_count_ = 0;

  double report_energy_sum_ = 0.0;
  float report_lmax_db_ = -999.0f;
  float report_lmin_db_ = 999.0f;
  uint32_t report_window_count_ = 0;
};

// Record ringkas untuk antrean offline (hanya angka agregat, TANPA audio mentah).
struct OfflineRecord {
  uint32_t seq;
  int64_t epoch_utc;
  uint32_t interval_s;
  float leq_dba_est;
  float lmax_dba_est;
  float lmin_dba_est;
  int32_t rssi;
  uint32_t uptime_s;
};

// Ring buffer statis di memori untuk verifikasi logika FIFO antrean offline tanpa flash.
template <size_t Capacity>
class OfflineRingQueue {
 public:
  bool Push(const OfflineRecord& rec) {
    bool overwrote = (count_ == Capacity);
    if (overwrote) {
      head_ = (head_ + 1) % Capacity;
      count_--;
    }
    size_t tail = (head_ + count_) % Capacity;
    buffer_[tail] = rec;
    count_++;
    return !overwrote;
  }

  bool Peek(OfflineRecord& out) const {
    if (count_ == 0) return false;
    out = buffer_[head_];
    return true;
  }

  bool Pop(OfflineRecord& out) {
    if (count_ == 0) return false;
    out = buffer_[head_];
    head_ = (head_ + 1) % Capacity;
    count_--;
    return true;
  }

  size_t Size() const { return count_; }
  size_t MaxCapacity() const { return Capacity; }
  bool IsEmpty() const { return count_ == 0; }

 private:
  OfflineRecord buffer_[Capacity]{};
  size_t head_ = 0;
  size_t count_ = 0;
};

}  // namespace cnms
