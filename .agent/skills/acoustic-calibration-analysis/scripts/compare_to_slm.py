#!/usr/bin/env python3
"""Bandingkan pembacaan alat CNMS dengan SLM pembanding.
Pemakaian: python compare_to_slm.py data.csv
CSV: slm_db,device_db[,condition]
"""
import csv, sys, math
from collections import defaultdict

def stats(pairs):
    n = len(pairs)
    diffs = [d - s for s, d in pairs]          # alat - SLM (dB)
    bias = sum(diffs) / n
    mae = sum(abs(x) for x in diffs) / n
    rmse = math.sqrt(sum(x * x for x in diffs) / n)
    ms = sum(s for s, _ in pairs) / n
    md = sum(d for _, d in pairs) / n
    num = sum((s - ms) * (d - md) for s, d in pairs)
    den = math.sqrt(sum((s - ms) ** 2 for s, _ in pairs) * sum((d - md) ** 2 for _, d in pairs))
    r = num / den if den else float("nan")
    return n, bias, mae, rmse, r

def main(path):
    groups = defaultdict(list)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            groups[row.get("condition") or "all"].append((float(row["slm_db"]), float(row["device_db"])))
    print("kondisi | n | bias(dB) | MAE(dB) | RMSE(dB) | r | saran offset(dB)")
    for cond, pairs in groups.items():
        n, bias, mae, rmse, r = stats(pairs)
        print(f"{cond} | {n} | {bias:+.2f} | {mae:.2f} | {rmse:.2f} | {r:.3f} | {-bias:+.2f}")
    print("\nCatatan: ini ESTIMASI. Validasi offset di kondisi lain sebelum klaim.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
