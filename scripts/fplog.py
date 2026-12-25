#!/usr/bin/env python3
"""
fplog.py - Hondata FlashPro CSV Datalog Safety Gate & VE Fuel Analyzer.

Enforces the AGENTS.md Phase 0 Hard Safety Gate and Tegiwa Phase 1 fuel-first
lambda correction math.

Usage:
    python scripts/fplog.py logs/pull_01.csv
    python scripts/fplog.py logs/pull_01.csv --target-lambda 0.86 --baseline-iat 78
"""

import argparse
import csv
import math
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Common FlashProManager CSV header aliases
COLUMN_ALIASES = {
    "rpm": ["RPM", "Engine Speed", "Engine RPM"],
    "ect": ["ECT", "Coolant", "Engine Coolant Temp", "ECT (F)"],
    "iat": ["IAT", "Intake Air", "Intake Air Temp", "IAT (F)"],
    "tpedal": ["TPedal", "TPS", "Throttle Pedal", "Throttle", "Throttle position"],
    "map": ["MAP", "MAP (kPa)", "MAP (mbar)", "Intake manifold absolute pressure"],
    "ign": ["IGN", "Ignition", "Ignition Timing", "Timing advance"],
    "k_control": ["K.Control", "Knock Control", "KControl"],
    "k_count": ["K.Count", "Knock Count", "KCount"],
    "k_retard": ["K.Retard", "Knock Retard", "KRetard"],
    "s_trim": ["S.TRIM", "STFT", "Short term fuel % trim - Bank 1"],
    "l_trim": ["L.TRIM", "LTFT", "Long term fuel % trim - Bank 1"],
    "af_corr": ["AF.Corr", "AF Corr", "Corrected Lambda", "Lambda"],
    "af_stock": ["AF", "AFR", "Air/Fuel"],
    "fuel_status": ["Fuel Status", "FuelStatus", "Loop Status"],
    "cam": ["CAM", "Cam Angle", "VTC"],
}


def find_col(headers: List[str], key: str) -> Optional[str]:
    lower_map = {h.strip().lower(): h for h in headers}
    for alias in COLUMN_ALIASES.get(key, []):
        if alias.lower() in lower_map:
            return lower_map[alias.lower()]
    return None


def parse_float(val: str) -> Optional[float]:
    if val is None:
        return None
    s = val.strip().replace("%", "")
    if not s:
        return None
    try:
        v = float(s)
        return None if math.isnan(v) or math.isinf(v) else v
    except ValueError:
        return None


def load_csv(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(f, delimiter=delimiter)
        headers = reader.fieldnames or []
        rows = [row for row in reader]
    return headers, rows


def extract_series(rows: List[Dict[str, str]], col: Optional[str]) -> List[float]:
    if not col:
        return []
    out = []
    for r in rows:
        v = parse_float(r.get(col, ""))
        if v is not None:
            out.append(v)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze FlashPro CSV datalog against Phase 0 safety gates.")
    parser.add_argument("csv_file", type=Path, help="Path to FlashPro CSV datalog export")
    parser.add_argument("--target-lambda", type=float, default=0.86, help="WOT target lambda (default: 0.86)")
    parser.add_argument("--baseline-iat", type=float, default=None, help="Baseline pull mean IAT (F) for delta check")
    parser.add_argument("--wot-tpedal", type=float, default=95.0, help="Min TPedal %% for WOT rows (default: 95)")
    parser.add_argument("--bin-size", type=int, default=500, help="RPM bin width for WOT lambda table (default: 500)")
    args = parser.parse_args()

    if not args.csv_file.exists():
        print(f"ERROR: File not found: {args.csv_file}", file=sys.stderr)
        return 1

    headers, rows = load_csv(args.csv_file)
    if not rows:
        print("ERROR: CSV has no data rows.", file=sys.stderr)
        return 1

    cols = {k: find_col(headers, k) for k in COLUMN_ALIASES}
    mapped_count = sum(1 for v in cols.values() if v is not None)
    print(f"=== fplog.py | {args.csv_file.name} ===")
    print(f"Rows: {len(rows)} | Mapped channels: {mapped_count}/{len(COLUMN_ALIASES)}")

    # Extract metrics for Phase 0 Safety Gate
    ect = extract_series(rows, cols["ect"])
    iat = extract_series(rows, cols["iat"])
    k_ctrl = extract_series(rows, cols["k_control"])
    k_cnt = extract_series(rows, cols["k_count"])
    k_ret = extract_series(rows, cols["k_retard"])
    f_stat = extract_series(rows, cols["fuel_status"])

    verdict = "PASS"
    flags: List[str] = []

    def escalate(level: str, msg: str) -> None:
        nonlocal verdict
        order = {"PASS": 0, "CAUTION": 1, "STOP": 2}
        if order[level] > order[verdict]:
            verdict = level
        flags.append(f"[{level}] {msg}")

    # 1. ECT check (>158 F / 70 C)
    if ect:
        ect_min, ect_max = min(ect), max(ect)
        if ect_min < 158.0:
            escalate("CAUTION", f"ECT dipped to {ect_min:.1f} F (< 158 F warm-up floor).")
        ect_summary = f"{ect_min:.1f} - {ect_max:.1f} F"
    else:
        escalate("CAUTION", "ECT channel not found.")
        ect_summary = "N/A"

    # 2. IAT check
    if iat:
        iat_mean = statistics.mean(iat)
        iat_summary = f"mean {iat_mean:.1f} F (min {min(iat):.1f}, max {max(iat):.1f})"
        if args.baseline_iat is not None:
            delta = iat_mean - args.baseline_iat
            iat_summary += f" | delta vs baseline: {delta:+.1f} F"
            if abs(delta) > 15.0:
                escalate("CAUTION", f"IAT delta {delta:+.1f} F exceeds +/-15 F baseline window.")
    else:
        iat_summary = "N/A"

    # 3. Knock sensor health
    if k_ctrl:
        # Normalize if logged as percentage (e.g., 55 instead of 0.55)
        k_norm = [v / 100.0 if v > 2.0 else v for v in k_ctrl]
        k_mean = statistics.mean(k_norm)
        k_max = max(k_norm)
        k_ctrl_summary = f"mean {k_mean:.2f} (min {min(k_norm):.2f}, max {k_max:.2f})"
        if k_mean >= 0.95:
            escalate("STOP", f"K.Control pinned near 1.00 ({k_mean:.2f}) - possible P0325 / open knock circuit.")
        elif k_max > 0.75:
            escalate("CAUTION", f"K.Control elevated (max {k_max:.2f}); normal pump-gas band is 0.50-0.65.")
    else:
        escalate("CAUTION", "K.Control channel missing (cannot confirm knock circuit health).")
        k_ctrl_summary = "N/A"

    if k_cnt:
        k_cnt_delta = max(k_cnt) - min(k_cnt)
        k_cnt_summary = f"start {min(k_cnt):.0f}, end {max(k_cnt):.0f} (delta {k_cnt_delta:.0f})"
        if k_cnt_delta > 0:
            escalate("CAUTION", f"K.Count incremented by {k_cnt_delta:.0f} during log.")
    else:
        k_cnt_summary = "N/A"

    if k_ret:
        k_ret_max = max(k_ret)
        k_ret_summary = f"max {k_ret_max:.2f} deg"
        if k_ret_max > 0.0:
            escalate("CAUTION", f"K.Retard active (max {k_ret_max:.2f} deg).")
    else:
        k_ret_summary = "N/A"

    # 4. Fuel Status == 8 error check
    if f_stat and any(int(round(v)) == 8 for v in f_stat):
        escalate("STOP", "Fuel Status == 8 (ECU error state) detected in log.")

    print("\n--- Phase 0: Safety & Data Quality Verdict ---")
    print(f"VERDICT:   {verdict}")
    print(f"ECT:       {ect_summary}")
    print(f"IAT:       {iat_summary}")
    print(f"K.Control: {k_ctrl_summary}")
    print(f"K.Count:   {k_cnt_summary}")
    print(f"K.Retard:  {k_ret_summary}")
    if flags:
        print("Flags:")
        for fl in flags:
            print(f"  {fl}")

    # Phase 1A: Closed-loop fuel trims (Fuel Status == 2, or all rows if Fuel Status missing)
    stft_vals, ltft_vals = [], []
    for r in rows:
        fs = parse_float(r.get(cols["fuel_status"], "")) if cols["fuel_status"] else 2.0
        if fs is not None and int(round(fs)) == 2:
            sv = parse_float(r.get(cols["s_trim"], "")) if cols["s_trim"] else None
            lv = parse_float(r.get(cols["l_trim"], "")) if cols["l_trim"] else None
            if sv is not None:
                stft_vals.append(sv)
            if lv is not None:
                ltft_vals.append(lv)

    print("\n--- Phase 1: Closed-Loop Trims (Fuel Status == 2) ---")
    if stft_vals or ltft_vals:
        s_mean = statistics.mean(stft_vals) if stft_vals else 0.0
        l_mean = statistics.mean(ltft_vals) if ltft_vals else 0.0
        print(f"S.TRIM mean: {s_mean:+.2f}% ({len(stft_vals)} rows)")
        print(f"L.TRIM mean: {l_mean:+.2f}% ({len(ltft_vals)} rows)")
        print(f"Combined:    {s_mean + l_mean:+.2f}% (target: +/-3.0%)")
    else:
        print("No closed-loop S.TRIM/L.TRIM data available.")

    # Phase 1B: WOT Lambda & VE Fuel Correction (Fuel Status == 4 or TPedal >= threshold)
    print(f"\n--- Phase 1: WOT Lambda & VE Fuel Correction (Target λ={args.target_lambda:.2f}, TPedal>={args.wot_tpedal:.0f}%) ---")
    lambda_col = cols["af_corr"]
    if not lambda_col:
        print("WARNING: AF.Corr / Corrected Lambda column not found. Do not tune WOT from uncorrected stock O2.")
        return 0

    bins: Dict[int, Dict[str, List[float]]] = {}
    for r in rows:
        rpm = parse_float(r.get(cols["rpm"], "")) if cols["rpm"] else None
        tpedal = parse_float(r.get(cols["tpedal"], "")) if cols["tpedal"] else None
        fs = parse_float(r.get(cols["fuel_status"], "")) if cols["fuel_status"] else None
        lam = parse_float(r.get(lambda_col, ""))
        if rpm is None or lam is None:
            continue
        if tpedal is not None and tpedal < args.wot_tpedal:
            continue
        if fs is not None and int(round(fs)) != 4:
            continue

        # Convert AFR to lambda if values look like gasoline AFR (>5.0)
        if lam > 5.0:
            lam = lam / 14.7

        b = int(rpm // args.bin_size) * args.bin_size
        entry = bins.setdefault(b, {"lam": [], "ign": [], "k_ret": []})
        entry["lam"].append(lam)
        if cols["ign"]:
            iv = parse_float(r.get(cols["ign"], ""))
            if iv is not None:
                entry["ign"].append(iv)
        if cols["k_retard"]:
            kr = parse_float(r.get(cols["k_retard"], ""))
            if kr is not None:
                entry["k_ret"].append(kr)

    if not bins:
        print("No qualifying WOT rows found (check TPedal >= 95% and Fuel Status == 4).")
        return 0

    print(f"{'RPM Bin':<12} {'N':>4} {'Meas λ':>8} {'Fuel Δ%':>9} {'Mean IGN':>9} {'Max K.Ret':>10}")
    print("-" * 58)
    for b in sorted(bins):
        data = bins[b]
        n = len(data["lam"])
        m_lam = statistics.mean(data["lam"])
        # New = Old * (Measured λ / Target λ) -> delta % = (Measured / Target - 1) * 100
        delta_pct = (m_lam / args.target_lambda - 1.0) * 100.0
        m_ign = f"{statistics.mean(data['ign']):.1f}°" if data["ign"] else "N/A"
        mx_kr = f"{max(data['k_ret']):.2f}°" if data["k_ret"] else "N/A"
        flag = " (!low N)" if n < 5 else ""
        print(f"{b:>4}-{b + args.bin_size - 1:<4}   {n:>4} {m_lam:>8.3f} {delta_pct:>+8.2f}% {m_ign:>9} {mx_kr:>10}{flag}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
