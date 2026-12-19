"""Unit test PC (Python/NumPy) untuk koefisien A-weighting C++, agregasi Leq, dan guardrail firmware."""

import math
from pathlib import Path
import re

import numpy as np

FIRMWARE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = FIRMWARE_DIR.parent
DSP_HEADER = FIRMWARE_DIR / "lib" / "cnms_dsp" / "cnms_dsp.h"


def _load_biquad_stages_from_cpp_header() -> list[tuple[float, float, float, float, float]]:
    """Membaca langsung koefisien kAWeighting48kStages dari cnms_dsp.h."""
    text = DSP_HEADER.read_text(encoding="utf-8")
    block_match = re.search(
        r"kAWeighting48kStages\[3\]\s*=\s*\{(.*?)\};", text, flags=re.DOTALL
    )
    assert block_match is not None, "kAWeighting48kStages[3] tidak ditemukan di cnms_dsp.h"

    rows = re.findall(r"\{([^}]+)\}", block_match.group(1))
    assert len(rows) == 3, f"Harus ada 3 stage biquad, ditemukan {len(rows)}"

    stages = []
    for row in rows:
        nums = [float(val.strip().rstrip("f")) for val in row.split(",")]
        assert len(nums) == 5
        stages.append(tuple(nums))
    return stages


def _run_df2t_float32(
    samples: np.ndarray, stages: list[tuple[float, float, float, float, float]]
) -> np.ndarray:
    """Menjalankan persamaan beda Direct Form II Transposed dalam float32 identik dengan C++."""
    signal = samples.astype(np.float32).copy()
    for b0, b1, b2, a1, a2 in stages:
        b0_f = np.float32(b0)
        b1_f = np.float32(b1)
        b2_f = np.float32(b2)
        a1_f = np.float32(a1)
        a2_f = np.float32(a2)
        z1 = np.float32(0.0)
        z2 = np.float32(0.0)
        out = np.empty_like(signal)
        for i in range(signal.shape[0]):
            x = signal[i]
            y = b0_f * x + z1
            z1 = b1_f * x - a1_f * y + z2
            z2 = b2_f * x - a2_f * y
            out[i] = y
        signal = out
    return signal


def _measure_sine_gain_db(freq_hz: float, stages: list[tuple[float, float, float, float, float]]) -> float:
    """Mengukur penguatan steady-state (dB) untuk nada uji sinus murni pada fs=48000 Hz."""
    fs = 48000
    duration_s = 2
    n = np.arange(fs * duration_s, dtype=np.float64)
    x = 0.5 * np.sin(2.0 * np.pi * freq_hz * n / fs)
    y = _run_df2t_float32(x, stages)

    # Lewati transien 1 detik pertama sebelum menghitung RMS steady-state
    x_ss = x[fs:].astype(np.float64)
    y_ss = y[fs:].astype(np.float64)
    rms_in = math.sqrt(float(np.mean(x_ss**2)))
    rms_out = math.sqrt(float(np.mean(y_ss**2)))
    return 20.0 * math.log10(rms_out / rms_in)


def test_a_weighting_sine_tones_iec61672() -> None:
    """Menguji respons nada 100 Hz (~ -19.1 dB), 1 kHz (0 dB), dan 10 kHz (~ -2.5 dB)."""
    stages = _load_biquad_stages_from_cpp_header()

    gain_100 = _measure_sine_gain_db(100.0, stages)
    gain_1k = _measure_sine_gain_db(1000.0, stages)
    gain_10k = _measure_sine_gain_db(10000.0, stages)

    rel_100 = gain_100 - gain_1k
    rel_10k = gain_10k - gain_1k

    # Referensi IEC 61672-1: 1 kHz = 0.0 dB
    assert abs(gain_1k) < 0.2

    # Target IEC 61672-1 di 100 Hz = -19.1 dB (terukur ~ -19.18 dB)
    assert abs(rel_100 - (-19.1)) < 0.5

    # Target IEC 61672-1 di 10 kHz = -2.5 dB (terukur ~ -1.90 dB akibat zero Nyquist bilinear)
    assert abs(rel_10k - (-2.5)) < 0.8


def test_window_rms_aggregation_and_calibration_offset() -> None:
    """Memastikan agregasi energi logaritmik dan pergeseran calibration_offset_db tepat."""
    stages = _load_biquad_stages_from_cpp_header()
    fs = 48000
    n = np.arange(fs, dtype=np.float64)

    # 2 detik berturut-turut: 1 detik nada pelan (amp 0.05) + 1 detik nada keras (amp 0.5)
    quiet_1s = _run_df2t_float32(0.05 * np.sin(2.0 * np.pi * 1000.0 * n / fs), stages)
    loud_1s = _run_df2t_float32(0.5 * np.sin(2.0 * np.pi * 1000.0 * n / fs), stages)

    def _window_db(sig: np.ndarray, offset_db: float) -> float:
        rms = math.sqrt(max(float(np.mean(sig.astype(np.float64) ** 2)), 1e-18))
        return 20.0 * math.log10(rms) + offset_db

    offset_a = 100.0
    offset_b = 112.5

    w_a = [_window_db(quiet_1s, offset_a), _window_db(loud_1s, offset_a)]
    w_b = [_window_db(quiet_1s, offset_b), _window_db(loud_1s, offset_b)]

    leq_a = 10.0 * math.log10(sum(10.0 ** (v / 10.0) for v in w_a) / len(w_a))
    leq_b = 10.0 * math.log10(sum(10.0 ** (v / 10.0) for v in w_b) / len(w_b))

    # Perubahan offset kalibrasi +12.5 dB harus menggeser tepat +12.5 dB
    assert math.isclose(leq_b - leq_a, 12.5, abs_tol=1e-6)
    assert min(w_a) <= leq_a <= max(w_a)
    # Selisih amplitudo 10x = 20 dB
    assert math.isclose(max(w_a) - min(w_a), 20.0, abs_tol=0.1)


def test_firmware_config_and_privacy_guardrails() -> None:
    """Memastikan config.example.h aman, config.h di-ignore, dan tidak ada upload audio mentah."""
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "firmware/**/config.h" in gitignore

    config_example = (FIRMWARE_DIR / "include" / "config.example.h").read_text(encoding="utf-8")
    assert "CHANGE_ME_WIFI_PASSWORD" in config_example
    assert "CNMS_CALIBRATION_OFFSET_DB" in config_example
    assert "TODO-VERIFY" in config_example

    main_cpp = (FIRMWARE_DIR / "src" / "main.cpp").read_text(encoding="utf-8")
    assert '"is_simulated"' in main_cpp
    assert "g_i2s_buffer" in main_cpp
    assert "g_mqtt.publish" in main_cpp
    # Pastikan buffer I2S mentah tidak pernah dikirim lewat g_mqtt.publish
    assert "g_mqtt.publish(topic, g_i2s_buffer" not in main_cpp
