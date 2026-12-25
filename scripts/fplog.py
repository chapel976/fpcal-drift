#!/usr/bin/env python3
"""
fplog.py - Hondata FlashPro CSV Datalog Safety Gate & VE Fuel Analyzer.

Enforces the AGENTS.md Phase 0 Hard Safety Gate and Tegiwa Phase 1 fuel-first
lambda correction math.

Usage:
    python3 scripts/fplog.py logs/pull_01.csv
    python3 scripts/fplog.py logs/pull_01.csv --target-lambda 0.86 --baseline-iat 78
    python3 scripts/fplog.py logs/pull_01.csv --temp-unit C --baseline-iat 25
"""

import argparse
import csv
import math
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

# Common FlashProManager CSV header aliases
COLUMN_ALIASES = {
    "rpm": ["RPM", "Engine Speed", "Engine RPM"],
    "ect": [
        "ECT",
        "Coolant",
        "Engine Coolant Temp",
        "ECT (F)",
        "ECT (C)",
        "Engine Coolant Temp (F)",
        "Engine Coolant Temp (C)",
    ],
    "iat": [
        "IAT",
        "Intake Air",
        "Intake Air Temp",
        "IAT (F)",
        "IAT (C)",
        "Intake Air Temp (F)",
        "Intake Air Temp (C)",
    ],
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

ECT_FLOOR_F = 158.0
ECT_FLOOR_C = 70.0
IAT_DELTA_MAX_F = 15.0
IAT_DELTA_MAX_C = 15.0 * 5.0 / 9.0  # ~8.3 C
K_CONTROL_STOP = 0.95
K_CONTROL_CAUTION = 0.75
K_CONTROL_WINDOW = 20

TEMP_UNIT_RE = re.compile(r"(?:\(|\[|°|\bdeg(?:rees?)?\s*)([fc])(?:\)|\]|\b)", re.IGNORECASE)


def find_col(headers: List[str], key: str) -> Optional[str]:
    lower_map = {h.strip().lower(): h for h in headers}
    for alias in COLUMN_ALIASES.get(key, []):
        if alias.lower() in lower_map:
            return lower_map[alias.lower()]
    return None


def detect_temp_unit(header: Optional[str]) -> Optional[str]:
    if not header:
        return None
    low = header.lower()
    if "celsius" in low:
        return "C"
    if "fahrenheit" in low:
        return "F"
    m = TEMP_UNIT_RE.search(header)
    if m:
        return m.group(1).upper()
    return None


def parse_float(val: Optional[str]) -> Optional[float]:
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


def normalize_k_control(values: Sequence[float]) -> List[float]:
    """Normalize K.Control to 0.0-1.0 ratio consistently across the full series."""
    if any(v > 2.0 for v in values):
        return [v / 100.0 for v in values]
    return list(values)


def max_rolling_mean(values: Sequence[float], window: int) -> Optional[float]:
    if len(values) < window or window <= 0:
        return None
    cur = sum(values[:window])
    best = cur
    for i in range(window, len(values)):
        cur += values[i] - values[i - window]
        if cur > best:
            best = cur
    return best / window


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze FlashPro CSV datalog against Phase 0 safety gates.")
    parser.add_argument("csv_file", type=Path, help="Path to FlashPro CSV datalog export")
    parser.add_argument("--target-lambda", type=float, default=0.86, help="WOT target lambda (default: 0.86)")
    parser.add_argument(
        "--baseline-iat",
        type=float,
        default=None,
        help="Baseline pull mean IAT (in active temp unit) for delta check",
    )
    parser.add_argument(
        "--temp-unit",
        choices=["F", "C"],
        default=None,
        help="Temperature unit for ECT/IAT thresholds (default: auto-detect from header, fallback F)",
    )
    parser.add_argument("--wot-tpedal", type=float, default=95.0, help="Min TPedal %% for WOT rows (default: 95)")
    parser.add_argument("--bin-size", type=int, default=500, help="RPM bin width for WOT lambda table (default: 500)")
    parser.add_argument(
        "--allow-missing-filters",
        action="store_true",
        help="Allow WOT lambda analysis even when TPedal or Fuel Status column is missing",
    )
    return parser


def analyze_rows(
    headers: List[str],
    rows: List[Dict[str, str]],
    *,
    target_lambda: float = 0.86,
    baseline_iat: Optional[float] = None,
    temp_unit: Optional[str] = None,
    wot_tpedal: float = 95.0,
    bin_size: int = 500,
    allow_missing_filters: bool = False,
) -> Dict:
    cols = {k: find_col(headers, k) for k in COLUMN_ALIASES}
    mapped_count = sum(1 for v in cols.values() if v is not None)

    verdict = "PASS"
    flags: List[str] = []
    notes: List[str] = []

    def escalate(level: str, msg: str) -> None:
        nonlocal verdict
        order = {"PASS": 0, "CAUTION": 1, "STOP": 2}
        if order[level] > order[verdict]:
            verdict = level
        flags.append(f"[{level}] {msg}")

    # Resolve temperature unit for ECT and IAT
    ect_header_unit = detect_temp_unit(cols["ect"])
    iat_header_unit = detect_temp_unit(cols["iat"])
    if temp_unit is not None:
        ect_unit = iat_unit = temp_unit
    else:
        detected = ect_header_unit or iat_header_unit
        if detected:
            ect_unit = ect_header_unit or detected
            iat_unit = iat_header_unit or detected
        else:
            ect_unit = iat_unit = "F"
            if cols["ect"] or cols["iat"]:
                notes.append("ECT/IAT unit not specified in header; assuming °F (use --temp-unit C to override).")

    ect_floor = ECT_FLOOR_C if ect_unit == "C" else ECT_FLOOR_F
    iat_delta_max = IAT_DELTA_MAX_C if iat_unit == "C" else IAT_DELTA_MAX_F

    # Extract metrics for Phase 0 Safety Gate
    ect = extract_series(rows, cols["ect"])
    iat = extract_series(rows, cols["iat"])
    k_ctrl_raw = extract_series(rows, cols["k_control"])
    k_cnt = extract_series(rows, cols["k_count"])
    k_ret = extract_series(rows, cols["k_retard"])
    f_stat = extract_series(rows, cols["fuel_status"])

    # 1. ECT check (>158 F / 70 C)
    if ect:
        ect_min, ect_max = min(ect), max(ect)
        if ect_min < ect_floor:
            escalate("CAUTION", f"ECT dipped to {ect_min:.1f} {ect_unit} (< {ect_floor:.1f} {ect_unit} warm-up floor).")
        ect_summary = f"{ect_min:.1f} - {ect_max:.1f} {ect_unit}"
    else:
        escalate("CAUTION", "ECT channel not found.")
        ect_summary = "N/A"

    # 2. IAT check
    iat_delta: Optional[float] = None
    if iat:
        iat_mean = statistics.mean(iat)
        iat_summary = f"mean {iat_mean:.1f} {iat_unit} (min {min(iat):.1f}, max {max(iat):.1f})"
        if baseline_iat is not None:
            iat_delta = iat_mean - baseline_iat
            iat_summary += f" | delta vs baseline: {iat_delta:+.1f} {iat_unit}"
            if abs(iat_delta) > iat_delta_max:
                escalate(
                    "CAUTION",
                    f"IAT delta {iat_delta:+.1f} {iat_unit} exceeds +/-{iat_delta_max:.1f} {iat_unit} baseline window.",
                )
    else:
        iat_summary = "N/A"

    # 3. Knock sensor health (overall mean, rolling window, and WOT subset)
    k_ctrl_mean: Optional[float] = None
    k_ctrl_roll_max: Optional[float] = None
    k_ctrl_wot_mean: Optional[float] = None
    if k_ctrl_raw:
        k_norm = normalize_k_control(k_ctrl_raw)
        k_ctrl_mean = statistics.mean(k_norm)
        k_ctrl_min, k_ctrl_max = min(k_norm), max(k_norm)
        k_ctrl_roll_max = max_rolling_mean(k_norm, K_CONTROL_WINDOW)

        # Compute WOT-subset K.Control mean when possible (handles short pulls < window)
        wot_k_vals: List[float] = []
        if cols["tpedal"]:
            is_pct = any(v > 2.0 for v in k_ctrl_raw)
            for r in rows:
                kv = parse_float(r.get(cols["k_control"], ""))
                tp = parse_float(r.get(cols["tpedal"], ""))
                fs = parse_float(r.get(cols["fuel_status"], "")) if cols["fuel_status"] else None
                if kv is None or tp is None or tp < wot_tpedal:
                    continue
                if cols["fuel_status"] and (fs is None or int(round(fs)) != 4):
                    continue
                wot_k_vals.append(kv / 100.0 if is_pct else kv)
        if wot_k_vals:
            k_ctrl_wot_mean = statistics.mean(wot_k_vals)

        k_ctrl_summary = f"mean {k_ctrl_mean:.2f} (min {k_ctrl_min:.2f}, max {k_ctrl_max:.2f})"
        if k_ctrl_roll_max is not None:
            k_ctrl_summary += f" | max {K_CONTROL_WINDOW}-row mean {k_ctrl_roll_max:.2f}"
        if k_ctrl_wot_mean is not None:
            k_ctrl_summary += f" | WOT mean {k_ctrl_wot_mean:.2f}"

        if k_ctrl_mean >= K_CONTROL_STOP:
            escalate(
                "STOP",
                f"K.Control pinned near 1.00 ({k_ctrl_mean:.2f}) - possible P0325 / open knock circuit.",
            )
        elif k_ctrl_roll_max is not None and k_ctrl_roll_max >= K_CONTROL_STOP:
            escalate(
                "STOP",
                f"K.Control {K_CONTROL_WINDOW}-row window pinned near 1.00 ({k_ctrl_roll_max:.2f}) - possible P0325 / open knock circuit.",
            )
        elif k_ctrl_wot_mean is not None and k_ctrl_wot_mean >= K_CONTROL_STOP:
            escalate(
                "STOP",
                f"K.Control pinned near 1.00 during WOT ({k_ctrl_wot_mean:.2f}) - possible P0325 / open knock circuit.",
            )
        elif k_ctrl_max > K_CONTROL_CAUTION:
            escalate("CAUTION", f"K.Control elevated (max {k_ctrl_max:.2f}); normal pump-gas band is 0.50-0.65.")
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
        k_ret_min, k_ret_max = min(k_ret), max(k_ret)
        k_ret_summary = f"min {k_ret_min:.2f} deg, max {k_ret_max:.2f} deg"
        if any(abs(v) > 0.0 for v in k_ret):
            peak = max(k_ret, key=abs)
            escalate("CAUTION", f"K.Retard active (peak {peak:.2f} deg; range {k_ret_min:.2f} to {k_ret_max:.2f} deg).")
    else:
        k_ret_summary = "N/A"

    # 4. Fuel Status == 8 error check
    if f_stat and any(int(round(v)) == 8 for v in f_stat):
        escalate("STOP", "Fuel Status == 8 (ECU error state) detected in log.")

    # Phase 1A: Closed-loop fuel trims (require Fuel Status == 2; fail closed if missing)
    stft_vals: List[float] = []
    ltft_vals: List[float] = []
    closed_loop_skipped_reason: Optional[str] = None
    if not cols["fuel_status"]:
        closed_loop_skipped_reason = "Fuel Status column missing (cannot separate closed-loop from open-loop rows)."
        escalate("CAUTION", "Fuel Status channel missing - skipped closed-loop trim averaging.")
    else:
        for r in rows:
            fs = parse_float(r.get(cols["fuel_status"], ""))
            if fs is not None and int(round(fs)) == 2:
                sv = parse_float(r.get(cols["s_trim"], "")) if cols["s_trim"] else None
                lv = parse_float(r.get(cols["l_trim"], "")) if cols["l_trim"] else None
                if sv is not None:
                    stft_vals.append(sv)
                if lv is not None:
                    ltft_vals.append(lv)

    # Phase 1B: WOT Lambda & VE Fuel Correction (require TPedal & Fuel Status unless overridden)
    wot_skipped_reason: Optional[str] = None
    bins: Dict[int, Dict[str, List[float]]] = {}
    missing_wot_filters = [name for name, key in (("TPedal", "tpedal"), ("Fuel Status", "fuel_status")) if not cols[key]]
    if not cols["af_corr"]:
        wot_skipped_reason = "AF.Corr / Corrected Lambda column not found. Do not tune WOT from uncorrected stock O2."
    elif missing_wot_filters and not allow_missing_filters:
        missing_str = ", ".join(missing_wot_filters)
        wot_skipped_reason = (
            f"Missing required WOT filter column(s): {missing_str}. "
            "Skipped WOT delta calculations (pass --allow-missing-filters to override)."
        )
        if not (missing_wot_filters == ["Fuel Status"]):
            escalate("CAUTION", f"Missing WOT filter column(s): {missing_str} - skipped WOT lambda analysis.")
    else:
        if missing_wot_filters and allow_missing_filters:
            missing_str = ", ".join(missing_wot_filters)
            notes.append(f"Bypassed missing WOT filter column(s) via --allow-missing-filters: {missing_str}.")

        lambda_col = cols["af_corr"]
        for r in rows:
            rpm = parse_float(r.get(cols["rpm"], "")) if cols["rpm"] else None
            tpedal = parse_float(r.get(cols["tpedal"], "")) if cols["tpedal"] else None
            fs = parse_float(r.get(cols["fuel_status"], "")) if cols["fuel_status"] else None
            lam = parse_float(r.get(lambda_col, ""))
            if rpm is None or lam is None:
                continue
            if cols["tpedal"] and (tpedal is None or tpedal < wot_tpedal):
                continue
            if cols["fuel_status"] and (fs is None or int(round(fs)) != 4):
                continue

            # Convert AFR to lambda if values look like gasoline AFR (>5.0)
            if lam > 5.0:
                lam = lam / 14.7

            b = int(rpm // bin_size) * bin_size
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

    return {
        "rows": len(rows),
        "cols": cols,
        "mapped_count": mapped_count,
        "verdict": verdict,
        "flags": flags,
        "notes": notes,
        "ect_unit": ect_unit,
        "iat_unit": iat_unit,
        "ect_summary": ect_summary,
        "iat_summary": iat_summary,
        "iat_delta": iat_delta,
        "k_ctrl_summary": k_ctrl_summary,
        "k_ctrl_mean": k_ctrl_mean,
        "k_ctrl_roll_max": k_ctrl_roll_max,
        "k_ctrl_wot_mean": k_ctrl_wot_mean,
        "k_cnt_summary": k_cnt_summary,
        "k_ret_summary": k_ret_summary,
        "closed_loop_skipped_reason": closed_loop_skipped_reason,
        "stft_vals": stft_vals,
        "ltft_vals": ltft_vals,
        "wot_skipped_reason": wot_skipped_reason,
        "bins": bins,
        "target_lambda": target_lambda,
        "wot_tpedal": wot_tpedal,
        "bin_size": bin_size,
    }


def print_report(filename: str, result: Dict) -> None:
    print(f"=== fplog.py | {filename} ===")
    print(f"Rows: {result['rows']} | Mapped channels: {result['mapped_count']}/{len(COLUMN_ALIASES)}")

    print("\n--- Phase 0: Safety & Data Quality Verdict ---")
    print(f"VERDICT:   {result['verdict']}")
    print(f"ECT:       {result['ect_summary']}")
    print(f"IAT:       {result['iat_summary']}")
    print(f"K.Control: {result['k_ctrl_summary']}")
    print(f"K.Count:   {result['k_cnt_summary']}")
    print(f"K.Retard:  {result['k_ret_summary']}")
    if result["notes"]:
        print("Notes:")
        for note in result["notes"]:
            print(f"  [NOTE] {note}")
    if result["flags"]:
        print("Flags:")
        for fl in result["flags"]:
            print(f"  {fl}")

    print("\n--- Phase 1: Closed-Loop Trims (Fuel Status == 2) ---")
    if result["closed_loop_skipped_reason"]:
        print(f"SKIPPED: {result['closed_loop_skipped_reason']}")
    elif result["stft_vals"] or result["ltft_vals"]:
        s_mean = statistics.mean(result["stft_vals"]) if result["stft_vals"] else 0.0
        l_mean = statistics.mean(result["ltft_vals"]) if result["ltft_vals"] else 0.0
        print(f"S.TRIM mean: {s_mean:+.2f}% ({len(result['stft_vals'])} rows)")
        print(f"L.TRIM mean: {l_mean:+.2f}% ({len(result['ltft_vals'])} rows)")
        print(f"Combined:    {s_mean + l_mean:+.2f}% (target: +/-3.0%)")
    else:
        print("No closed-loop S.TRIM/L.TRIM data available.")

    print(
        f"\n--- Phase 1: WOT Lambda & VE Fuel Correction "
        f"(Target λ={result['target_lambda']:.2f}, TPedal>={result['wot_tpedal']:.0f}%) ---"
    )
    if result["wot_skipped_reason"]:
        print(f"WARNING: {result['wot_skipped_reason']}")
        return

    bins = result["bins"]
    if not bins:
        print(f"No qualifying WOT rows found (check TPedal >= {result['wot_tpedal']:.0f}% and Fuel Status == 4).")
        return

    bin_size = result["bin_size"]
    print(f"{'RPM Bin':<12} {'N':>4} {'Meas λ':>8} {'Fuel Δ%':>9} {'Mean IGN':>9} {'Peak K.Ret':>10}")
    print("-" * 58)
    for b in sorted(bins):
        data = bins[b]
        n = len(data["lam"])
        m_lam = statistics.mean(data["lam"])
        # New = Old * (Measured λ / Target λ) -> delta % = (Measured / Target - 1) * 100
        delta_pct = (m_lam / result["target_lambda"] - 1.0) * 100.0
        m_ign = f"{statistics.mean(data['ign']):.1f}°" if data["ign"] else "N/A"
        pk_kr = f"{max(data['k_ret'], key=abs):.2f}°" if data["k_ret"] else "N/A"
        flag = " (!low N)" if n < 5 else ""
        print(f"{b:>4}-{b + bin_size - 1:<4}   {n:>4} {m_lam:>8.3f} {delta_pct:>+8.2f}% {m_ign:>9} {pk_kr:>10}{flag}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if not args.csv_file.exists():
        print(f"ERROR: File not found: {args.csv_file}", file=sys.stderr)
        return 1

    headers, rows = load_csv(args.csv_file)
    if not rows:
        print("ERROR: CSV has no data rows.", file=sys.stderr)
        return 1

    result = analyze_rows(
        headers,
        rows,
        target_lambda=args.target_lambda,
        baseline_iat=args.baseline_iat,
        temp_unit=args.temp_unit,
        wot_tpedal=args.wot_tpedal,
        bin_size=args.bin_size,
        allow_missing_filters=args.allow_missing_filters,
    )
    print_report(args.csv_file.name, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
