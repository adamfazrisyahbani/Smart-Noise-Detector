#include "cnms_dsp.h"

#include <algorithm>
#include <cmath>

namespace cnms {

BiquadSection::BiquadSection(const BiquadCoeffs& coeffs) : coeffs_(coeffs) {}

void BiquadSection::Reset() {
  z1_ = 0.0f;
  z2_ = 0.0f;
}

float BiquadSection::Process(float input) {
  // Direct Form II Transposed: stabil pada aritmetika float 32-bit
  const float output = coeffs_.b0 * input + z1_;
  z1_ = coeffs_.b1 * input - coeffs_.a1 * output + z2_;
  z2_ = coeffs_.b2 * input - coeffs_.a2 * output;
  return output;
}

AWeightingFilter48k::AWeightingFilter48k()
    : stages_{
          BiquadSection(kAWeighting48kStages[0]),
          BiquadSection(kAWeighting48kStages[1]),
          BiquadSection(kAWeighting48kStages[2]),
      } {}

void AWeightingFilter48k::Reset() {
  for (auto& stage : stages_) {
    stage.Reset();
  }
}

float AWeightingFilter48k::ProcessSample(float sample) {
  float value = sample;
  for (auto& stage : stages_) {
    value = stage.Process(value);
  }
  return value;
}

float ConvertI2s24In32ToFloat(int32_t raw_sample) {
  // INMP441 mengirim 24-bit signed two's complement di MSB slot 32-bit.
  const int32_t signed_24 = raw_sample >> 8;
  const float normalized = static_cast<float>(signed_24) / 8388608.0f;
  return std::max(-1.0f, std::min(1.0f, normalized));
}

NoiseAggregator::NoiseAggregator(uint32_t sample_rate_hz,
                                 uint32_t window_seconds,
                                 uint32_t report_interval_s,
                                 float calibration_offset_db)
    : samples_per_window_(std::max<uint32_t>(1, sample_rate_hz * std::max<uint32_t>(1, window_seconds))),
      windows_per_report_(std::max<uint32_t>(1, report_interval_s / std::max<uint32_t>(1, window_seconds))),
      report_interval_s_(std::max<uint32_t>(1, report_interval_s)),
      calibration_offset_db_(calibration_offset_db) {}

void NoiseAggregator::SetCalibrationOffsetDb(float offset_db) {
  calibration_offset_db_ = offset_db;
}

void NoiseAggregator::Reset() {
  filter_.Reset();
  window_sum_sq_ = 0.0;
  window_sample_count_ = 0;
  report_energy_sum_ = 0.0;
  report_lmax_db_ = -999.0f;
  report_lmin_db_ = 999.0f;
  report_window_count_ = 0;
}

AggregatedReport NoiseAggregator::PushSample(float normalized_sample) {
  AggregatedReport result;
  const float weighted = filter_.ProcessSample(normalized_sample);
  window_sum_sq_ += static_cast<double>(weighted) * static_cast<double>(weighted);
  window_sample_count_++;

  if (window_sample_count_ < samples_per_window_) {
    return result;
  }

  // Hitung RMS per jendela (mis. 1 detik) dan konversi memakai calibration_offset_db_
  const double mean_sq = window_sum_sq_ / static_cast<double>(window_sample_count_);
  const double rms = std::sqrt(std::max(mean_sq, 1e-18));
  const float leq_window_db =
      static_cast<float>(20.0 * std::log10(rms)) + calibration_offset_db_;

  window_sum_sq_ = 0.0;
  window_sample_count_ = 0;

  // Akumulasi energi logaritmik untuk Leq interval laporan (mis. 60 detik)
  report_energy_sum_ += std::pow(10.0, static_cast<double>(leq_window_db) / 10.0);
  if (leq_window_db > report_lmax_db_) report_lmax_db_ = leq_window_db;
  if (leq_window_db < report_lmin_db_) report_lmin_db_ = leq_window_db;
  report_window_count_++;

  if (report_window_count_ < windows_per_report_) {
    return result;
  }

  const double mean_energy = report_energy_sum_ / static_cast<double>(report_window_count_);
  result.ready = true;
  result.leq_dba_est = static_cast<float>(10.0 * std::log10(std::max(mean_energy, 1e-18)));
  result.lmax_dba_est = report_lmax_db_;
  result.lmin_dba_est = report_lmin_db_;
  result.interval_s = report_interval_s_;

  report_energy_sum_ = 0.0;
  report_lmax_db_ = -999.0f;
  report_lmin_db_ = 999.0f;
  report_window_count_ = 0;
  return result;
}

}  // namespace cnms
