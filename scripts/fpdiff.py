#!/usr/bin/env python3
"""
fpdiff.py - Diff two Hondata FlashPro calibration text exports from main.lua.

Summarizes only modified tables, cell-diff counts, and numeric min/max/mean
deltas so agents never have to load entire raw exports into context.

Usage:
    python scripts/fpdiff.py exports/factory.txt exports/tuned.txt
    python scripts/fpdiff.py exports/rev1.txt exports/rev2.txt --table "Ignition high"
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HEADER_RE = re.compile(r"^\[(\d+)\]\s+(.+?)\s*\|\s*(.*)$")
LAYER_RE = re.compile(r"^\s*---\s*(Layer|Cam)\s*(\d+)\s*---", re.IGNORECASE)
VAL_LINE_RE = re.compile(r"^\s*(?:value|vals|r\d+):\s*(.*)$", re.IGNORECASE)


def try_float(token: str) -> Optional[float]:
    try:
        return float(token)
    except ValueError:
        return None


def parse_export(path: Path) -> Dict[str, Dict]:
    """Parse a main.lua text export into {table_key: {name, meta, cells}}."""
    tables: Dict[str, Dict] = {}
    current_key: Optional[str] = None
    current_layer = "base"

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                continue

            hm = HEADER_RE.match(line)
            if hm:
                idx, name, meta = hm.group(1), hm.group(2).strip(), hm.group(3).strip()
                current_key = f"[{idx}] {name}"
                current_layer = "base"
                tables[current_key] = {"idx": idx, "name": name, "meta": meta, "layers": {}}
                continue

            if current_key is None:
                continue

            lm = LAYER_RE.match(line)
            if lm:
                current_layer = f"{lm.group(1).title()} {lm.group(2)}"
                tables[current_key]["layers"].setdefault(current_layer, [])
                continue

            # Handle value:/vals:/r01: prefixes from various main.lua versions
            vm = VAL_LINE_RE.match(line)
            payload = vm.group(1).strip() if vm else line.strip()

            # Skip separator lines
            if payload.startswith("===") or payload.startswith("---"):
                continue

            tokens = [t.strip() for t in re.split(r"[\t,]+", payload) if t.strip()]
            if not tokens:
                continue

            tables[current_key]["layers"].setdefault(current_layer, []).append(tokens)

    return tables


def diff_tables(
    base: Dict[str, Dict],
    rev: Dict[str, Dict],
    filter_text: Optional[str] = None,
) -> Tuple[List[Dict], List[str], List[str]]:
    all_keys = sorted(set(base) | set(rev))
    if filter_text:
        ft = filter_text.lower()
        all_keys = [k for k in all_keys if ft in k.lower()]

    only_base = [k for k in all_keys if k in base and k not in rev]
    only_rev = [k for k in all_keys if k in rev and k not in base]
    modified: List[Dict] = []

    for k in all_keys:
        if k not in base or k not in rev:
            continue

        b_layers = base[k]["layers"]
        r_layers = rev[k]["layers"]
        layer_names = sorted(set(b_layers) | set(r_layers))

        changed_cells = 0
        total_cells = 0
        deltas: List[float] = []
        sample_changes: List[str] = []

        for ln in layer_names:
            b_rows = b_layers.get(ln, [])
            r_rows = r_layers.get(ln, [])
            max_r = max(len(b_rows), len(r_rows))
            for ri in range(max_r):
                br = b_rows[ri] if ri < len(b_rows) else []
                rr = r_rows[ri] if ri < len(r_rows) else []
                max_c = max(len(br), len(rr))
                for ci in range(max_c):
                    total_cells += 1
                    bv = br[ci] if ci < len(br) else "<missing>"
                    rv = rr[ci] if ci < len(rr) else "<missing>"
                    if bv == rv:
                        continue

                    bf, rf = try_float(bv), try_float(rv)
                    if bf is not None and rf is not None:
                        if abs(rf - bf) < 1e-6:
                            continue
                        changed_cells += 1
                        d = rf - bf
                        deltas.append(d)
                        if len(sample_changes) < 5:
                            loc = f"{ln} r{ri + 1}c{ci + 1}" if ln != "base" else f"r{ri + 1}c{ci + 1}"
                            sample_changes.append(f"{loc}: {bv} -> {rv} ({d:+.4g})")
                    else:
                        changed_cells += 1
                        if len(sample_changes) < 5:
                            loc = f"{ln} r{ri + 1}c{ci + 1}" if ln != "base" else f"r{ri + 1}c{ci + 1}"
                            sample_changes.append(f"{loc}: {bv} -> {rv}")

        if changed_cells > 0:
            modified.append(
                {
                    "key": k,
                    "changed": changed_cells,
                    "total": total_cells,
                    "deltas": deltas,
                    "samples": sample_changes,
                }
            )

    return modified, only_base, only_rev


def main() -> int:
    parser = argparse.ArgumentParser(description="Diff two main.lua FlashPro calibration text exports.")
    parser.add_argument("base_file", type=Path, help="Baseline export (e.g. exports/factory.txt)")
    parser.add_argument("rev_file", type=Path, help="Revision export (e.g. exports/tuned.txt)")
    parser.add_argument("--table", type=str, default=None, help="Filter to table names containing this substring")
    parser.add_argument("--samples", action="store_true", help="Show up to 5 sample cell changes per table")
    args = parser.parse_args()

    if not args.base_file.exists():
        print(f"ERROR: Base file not found: {args.base_file}", file=sys.stderr)
        return 1
    if not args.rev_file.exists():
        print(f"ERROR: Revision file not found: {args.rev_file}", file=sys.stderr)
        return 1

    base = parse_export(args.base_file)
    rev = parse_export(args.rev_file)
    modified, only_base, only_rev = diff_tables(base, rev, args.table)

    print(f"=== fpdiff.py | {args.base_file.name} -> {args.rev_file.name} ===")
    print(f"Tables parsed: base={len(base)}, rev={len(rev)} | Modified tables: {len(modified)}")
    if only_base:
        print(f"Only in base: {len(only_base)}")
    if only_rev:
        print(f"Only in rev:  {len(only_rev)}")

    if not modified:
        print("\nNo cell differences found.")
        return 0

    print(f"\n{'Table':<42} {'Diffs':>8} {'Min Δ':>9} {'Max Δ':>9} {'Mean Δ':>9}")
    print("-" * 81)
    for m in modified:
        if m["deltas"]:
            mn = f"{min(m['deltas']):+.3f}"
            mx = f"{max(m['deltas']):+.3f}"
            avg = f"{sum(m['deltas']) / len(m['deltas']):+.3f}"
        else:
            mn = mx = avg = "n/a"
        print(f"{m['key'][:41]:<42} {m['changed']:>8} {mn:>9} {mx:>9} {avg:>9}")
        if args.samples:
            for s in m["samples"]:
                print(f"    {s}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
