"""Unit test untuk skrip analisis perbandingan CNMS vs SLM (tools/compare_to_slm.py)."""

import json
import math
from pathlib import Path

import pytest

from compare_to_slm import analyze_csv, compute_slm_stats, main


def test_compute_slm_stats_exact_metrics() -> None:
    """Memverifikasi rumus bias, MAE, RMSE, korelasi Pearson r, dan saran offset."""
    # Selisih tetap: device = slm - 2.0 -> bias = -2.0, MAE = 2.0, RMSE = 2.0, r = 1.0, offset = +2.0
    pairs = [(50.0, 48.0), (60.0, 58.0), (70.0, 68.0), (80.0, 78.0)]
    stats = compute_slm_stats("ref", pairs)

    assert stats.n == 4
    assert stats.slm_min_db == 50.0
    assert stats.slm_max_db == 80.0
    assert math.isclose(stats.bias_db, -2.0, abs_tol=1e-9)
    assert math.isclose(stats.mae_db, 2.0, abs_tol=1e-9)
    assert math.isclose(stats.rmse_db, 2.0, abs_tol=1e-9)
    assert stats.pearson_r is not None and math.isclose(stats.pearson_r, 1.0, abs_tol=1e-9)
    assert math.isclose(stats.suggested_calibration_offset_db, 2.0, abs_tol=1e-9)


def test_analyze_sample_dummy_csv_and_json_cli(capsys) -> None:
    """Menguji skrip CLI pada sample_slm_dummy.csv dan opsi --json."""
    sample_csv = Path(__file__).resolve().parents[1] / "sample_slm_dummy.csv"
    results = analyze_csv(sample_csv)
    conditions = {r.condition for r in results}
    assert {
        "dummy_pink_noise_1m",
        "dummy_ruang_tenang",
        "dummy_area_ramai",
        "all_combined",
    } == conditions

    code = main([str(sample_csv), "--json"])
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "estimasi"
    assert len(out["results"]) == 4


def test_rejects_invalid_or_missing_csv(tmp_path: Path) -> None:
    """Menolak file tidak ada, header kurang, atau nilai non-numerik."""
    assert main([str(tmp_path / "missing.csv")]) == 1

    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("slm_db,device_db\n65.0,not_a_number\n", encoding="utf-8")
    with pytest.raises(ValueError):
        analyze_csv(bad_csv)
