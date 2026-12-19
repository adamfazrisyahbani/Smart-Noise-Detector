#!/usr/bin/env python3
"""Skrip analisis perbandingan pembacaan alat CNMS terhadap Sound Level Meter (SLM).

Pemakaian:
  python tools/compare_to_slm.py tools/sample_slm_dummy.csv
  python tools/compare_to_slm.py data.csv --json

Format CSV:
  slm_db,device_db[,condition]

Aturan metrik:
  Memakai selisih dB (bias, MAE, RMSE) dan korelasi Pearson (r), BUKAN persen selisih.
  Hasil kalibrasi tetap berstatus ESTIMASI sampai divalidasi lintas kondisi.
"""

import argparse
from collections import defaultdict
import csv
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import sys


@dataclass(frozen=True)
class SlmComparisonStats:
    """Ringkasan statistik perbandingan CNMS vs SLM dalam satuan dB."""

    condition: str
    n: int
    slm_min_db: float
    slm_max_db: float
    bias_db: float
    mae_db: float
    rmse_db: float
    pearson_r: float | None
    suggested_calibration_offset_db: float


def compute_slm_stats(condition: str, pairs: list[tuple[float, float]]) -> SlmComparisonStats:
    """Menghitung bias (dB), MAE (dB), RMSE (dB), korelasi r, dan saran offset (-bias)."""
    if not pairs:
        raise ValueError(f"Tidak ada pasangan data pada kondisi '{condition}'.")

    n = len(pairs)
    slm_vals = [s for s, _ in pairs]
    dev_vals = [d for _, d in pairs]
    diffs = [d - s for s, d in pairs]  # device - SLM (dB)

    bias = sum(diffs) / n
    mae = sum(abs(x) for x in diffs) / n
    rmse = math.sqrt(sum(x * x for x in diffs) / n)

    mean_s = sum(slm_vals) / n
    mean_d = sum(dev_vals) / n
    num = sum((s - mean_s) * (d - mean_d) for s, d in pairs)
    den_s = sum((s - mean_s) ** 2 for s in slm_vals)
    den_d = sum((d - mean_d) ** 2 for d in dev_vals)
    denom = math.sqrt(den_s * den_d)
    pearson_r = (num / denom) if denom > 0.0 else None

    return SlmComparisonStats(
        condition=condition,
        n=n,
        slm_min_db=min(slm_vals),
        slm_max_db=max(slm_vals),
        bias_db=bias,
        mae_db=mae,
        rmse_db=rmse,
        pearson_r=pearson_r,
        suggested_calibration_offset_db=-bias,
    )


def load_csv_pairs(csv_path: Path) -> dict[str, list[tuple[float, float]]]:
    """Membaca CSV slm_db,device_db[,condition] tanpa membuang baris bermasalah secara diam-diam."""
    if not csv_path.exists():
        raise FileNotFoundError(f"File CSV tidak ditemukan: {csv_path}")

    groups: dict[str, list[tuple[float, float]]] = defaultdict(list)
    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or not {"slm_db", "device_db"}.issubset(set(reader.fieldnames)):
            raise ValueError("Header CSV wajib memiliki kolom 'slm_db' dan 'device_db'.")

        for line_no, row in enumerate(reader, start=2):
            try:
                slm_val = float(row["slm_db"])
                dev_val = float(row["device_db"])
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Baris {line_no} memiliki nilai non-numerik (jangan buang data tanpa alasan tertulis): {row}"
                ) from exc

            if not (math.isfinite(slm_val) and math.isfinite(dev_val)):
                raise ValueError(f"Baris {line_no} mengandung nilai NaN/Inf.")

            cond = (row.get("condition") or "all").strip() or "all"
            groups[cond].append((slm_val, dev_val))

    if not groups:
        raise ValueError("File CSV tidak memiliki baris data.")
    return dict(groups)


def analyze_csv(csv_path: Path) -> list[SlmComparisonStats]:
    """Menganalisis CSV perbandingan per kondisi serta ringkasan gabungan bila > 1 kondisi."""
    groups = load_csv_pairs(csv_path)
    results = [compute_slm_stats(cond, pairs) for cond, pairs in groups.items()]
    if len(groups) > 1:
        all_pairs = [pair for pairs in groups.values() for pair in pairs]
        results.append(compute_slm_stats("all_combined", all_pairs))
    return results


def main(argv: list[str] | None = None) -> int:
    """Entrypoint CLI skrip perbandingan SLM."""
    parser = argparse.ArgumentParser(
        description="Analisis perbandingan alat CNMS vs SLM pembanding (satuan dB)."
    )
    parser.add_argument("csv_path", type=Path, help="Path ke file CSV (slm_db,device_db[,condition]).")
    parser.add_argument("--json", action="store_true", help="Tampilkan output dalam format JSON.")
    args = parser.parse_args(argv)

    try:
        results = analyze_csv(args.csv_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(
            json.dumps(
                {
                    "status": "estimasi",
                    "note": "Validasi offset di kondisi lain sebelum mengklaim kesesuaian.",
                    "results": [asdict(r) for r in results],
                },
                indent=2,
            )
        )
        return 0

    print("kondisi | n | rentang_SLM(dB) | bias(dB) | MAE(dB) | RMSE(dB) | r | saran_offset_db")
    for item in results:
        r_str = f"{item.pearson_r:.3f}" if item.pearson_r is not None else "n/a"
        print(
            f"{item.condition} | {item.n} | {item.slm_min_db:.1f}-{item.slm_max_db:.1f} | "
            f"{item.bias_db:+.2f} | {item.mae_db:.2f} | {item.rmse_db:.2f} | {r_str} | "
            f"{item.suggested_calibration_offset_db:+.2f}"
        )
    print(
        "\nCatatan: hasil tetap berstatus ESTIMASI. Cantumkan toleransi SLM pembanding dan "
        "validasi ulang di jarak, sumber suara, serta ruangan berbeda."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
