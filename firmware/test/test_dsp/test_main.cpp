#include <unity.h>

#include <cmath>

#include "cnms_dsp.h"

void test_a_weighting_1khz_near_zero_db() {
  cnms::AWeightingFilter48k filter;
  const double two_pi = 6.283185307179586;
  const uint32_t fs = cnms::kSampleRateHz;
  const double freq = 1000.0;

  double sum_sq_in = 0.0;
  double sum_sq_out = 0.0;
  const uint32_t total_samples = fs * 2;
  const uint32_t steady_start = fs;

  for (uint32_t n = 0; n < total_samples; n++) {
    const float x = 0.5f * static_cast<float>(std::sin(two_pi * freq * n / fs));
    const float y = filter.ProcessSample(x);
    if (n >= steady_start) {
      sum_sq_in += static_cast<double>(x) * x;
      sum_sq_out += static_cast<double>(y) * y;
    }
  }

  const double gain_db = 10.0 * std::log10(sum_sq_out / sum_sq_in);
  TEST_ASSERT_FLOAT_WITHIN(0.2f, 0.0f, static_cast<float>(gain_db));
}

void test_noise_aggregator_applies_calibration_offset() {
  cnms::NoiseAggregator agg_zero(1000, 1, 2, 0.0f);
  cnms::NoiseAggregator agg_offset(1000, 1, 2, 100.0f);

  cnms::AggregatedReport r1{};
  cnms::AggregatedReport r2{};
  const double two_pi = 6.283185307179586;

  // Catatan: memakai 1000 Hz hanya untuk menguji konversi offset & agregasi jendela
  for (uint32_t n = 0; n < 2000; n++) {
    const float x = 0.1f * static_cast<float>(std::sin(two_pi * 1000.0 * n / 48000.0));
    r1 = agg_zero.PushSample(x);
    r2 = agg_offset.PushSample(x);
  }
  TEST_ASSERT_TRUE(r1.ready);
  TEST_ASSERT_TRUE(r2.ready);
  TEST_ASSERT_FLOAT_WITHIN(0.1f, 100.0f, r2.leq_dba_est - r1.leq_dba_est);
}

void test_offline_ring_queue_fifo_and_bounded_capacity() {
  cnms::OfflineRingQueue<3> q;
  for (uint32_t seq = 1; seq <= 4; seq++) {
    cnms::OfflineRecord rec{seq, 1700000000 + seq, 60, 50.0f, 55.0f, 45.0f, -60, seq * 60};
    q.Push(rec);
  }
  TEST_ASSERT_EQUAL_UINT32(3, q.Size());

  cnms::OfflineRecord out{};
  TEST_ASSERT_TRUE(q.Pop(out));
  TEST_ASSERT_EQUAL_UINT32(2, out.seq);
  TEST_ASSERT_TRUE(q.Pop(out));
  TEST_ASSERT_EQUAL_UINT32(3, out.seq);
  TEST_ASSERT_TRUE(q.Pop(out));
  TEST_ASSERT_EQUAL_UINT32(4, out.seq);
  TEST_ASSERT_TRUE(q.IsEmpty());
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_a_weighting_1khz_near_zero_db);
  RUN_TEST(test_noise_aggregator_applies_calibration_offset);
  RUN_TEST(test_offline_ring_queue_fifo_and_bounded_capacity);
  return UNITY_END();
}
