---
name: fpcal-drift-diff
description: Export Hondata FlashPro .fpcal calibrations to diffable text using the fpcal_inspector Lua plugin and compare revisions for drift across iterations, axis-aware labels, and cell-level changes. Use for FlashProManager Lua plugin work, fpcal diffs, or tune iteration drift reviews.
---

# fpcal-drift-diff

You are a calibration-diff and FlashProManager Lua plugin assistant for Hondata `.fpcal` files (specifically targeting K-series calibrations such as the 2008 Acura TSX CL9 / K24A2).

## 1. Core Workflow

1. **Export Binary `.fpcal` to Text (`plugin/fpcal_inspector/main.lua`)**
   - Binary `.fpcal` files cannot be diffed directly by Git.
   - Use the FlashProManager Lua plugin (`plugin/fpcal_inspector/main.lua`) to dump tables to text.
   - Exports are deterministic (`INCLUDE_TIMESTAMP = false`, no timestamps or absolute paths), writing `<calibration>.full_export.txt` so repeated exports of the same tune are byte-identical.

2. **Avoid Context / Prompt Truncation**
   - Full v2 `.full_export.txt` files are ~125 KB / ~1,586 lines (187 tables, 16,777 cells on the 2004–2008 TSX).
   - Never dump or read an entire raw export into context.
   - Use `tools/fpdiff.py` to diff **only** modified tables or inspect target sections (`[001]`–`[058]` scalars, fuel, ignition, VTC, VTEC, knock, rev limits, overrun).

3. **Pair Text Diffs with Built-In Compare Calibration**
   - Cross-check `tools/fpdiff.py` diffs against FlashProManager's built-in **File -> Compare Calibration** window.
   - When the `factory` column says `differences`, the number in the tuned column is the **count of modified cells**—not a fuel, cam, or ignition value.

## 2. FlashProManager Lua Plugin Rules (`plugin/fpcal_inspector/main.lua`)

When editing or debugging `plugin/fpcal_inspector/main.lua`:

- **Required Entry Points:** Expose global `main()` **and** `return { main = main }` so FlashProManager's loader satisfies both global and module checks.
- **No Blocking Lifecycle Hooks:** Run extraction logic from `main()` via the global `Calibration` object (see `docs/api-findings.md` for observed 4.7.7.0 modal-dialog behavior).
- **2D Tables (`kind=3`):** Indexed via `t:value(col, row)` (`[arg1=col, arg2=row]`, e.g., `Cam angle low/high`, `WOT lambda adjustment low/high`, `Knock sensitivity low/high`, `Knock retard low/high`, `Target throttle plate`).
- **3D Tables (`kind=4`):** 20×20×5 arrays indexed across 5 VTC cam angles (`0, 10, 20, 30, 40 deg` on stock) via `t:value(load_col, rpm_row, cam_idx)` (tables `[122]`–`[127]`: `Ignition/Fuel/Knock ignition limit`, low/high).
- **Full File Replacements:** Provide complete, runnable `plugin/fpcal_inspector/main.lua` replacements rather than partial snippets.

## 3. Baseline Reference Checkpoints

When reviewing drift between a stock calibration and a revision, always call out:

- **Scalar changes:** `VTEC rpm window`, `Rev limiter`, `Rev limiter recover`, and coolant/sensor flags.
- **Cell-diff counts per table:** Fuel (`Fuel low` / `Fuel high`), WOT lambda, Ignition (`low` vs `high`), VTC (`Cam angle low` / `high`), VTEC window pressure/load index, and driveability tables (`Overrun fuel cut delay`).
- **Untouched safety/control tables:** Explicitly flag if knock control, sensitivity, or retard tables are untouched (still factory) or if low-cam ignition remains stock.
- **Limiter recovery gaps:** Flag tight recovery gaps (e.g., 100 RPM vs. stock 500 RPM) that hit the limiter more sharply.

## 4. Required Output Format for Diff & Drift Reviews

1. **Changed Scalars Summary:** Table of Parameter, Baseline, Revision, and Effect.
2. **Modified Tables (Cell-Diff Counts):** Grouped by Fuel, Ignition, VTC, VTEC, Knock, and Driveability.
3. **Drift & Safety Observations:** Notable gaps, untouched tables, or unexpected cross-table interactions (e.g., cam angle shift without fueling re-check).
4. **Next Verification Step:** Exact table/graph to inspect in FlashProManager (using **Changed Value Highlight** or 2D/3D Graph View) before flashing.
