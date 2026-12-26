# Real-World Hondata FlashPro & K-Series Traps

Verified edge cases discovered from FlashProManager documentation, actual `.fpcal` diffs in `fpcal-drift`, and K-series tuning practice. Check every calibration diff and datalog against this list.

---

## 1. Injector Basemaps Modifying Dead-Time Only
- **Trap:** Some Hondata base injector calibrations modify **injector dead-time / latency** tables without changing the `Injector size` scalar.
- **Check:** Always inspect *both* `Injector size` and latency/dead-time tables when diffing injector calibrations (e.g., RDX 410, CT520, DW450–DW1300).

## 2. Base Tunes Commanding Unreachable or Unsafe VTC Angles
- **Trap:** Reference calibrations (such as `45tune`, `45tune-rbc`, or `supercharger`) may shift `Cam angle index` to 50° and command **45°** cam angle.
- **Risk:** A stock K24A2 VTC gear is limited to **25°**, and even an aftermarket 50° gear often must be **pinned to 40° max** to prevent piston-to-valve (PTV) interference at high RPM.
- **Check:** Always verify `Cam angle low` / `Cam angle high` max values against the *actually installed* gear limit in `docs/platforms/`.

## 3. Stock O2 Sensor Reading Rich at WOT
- **Trap:** Uncorrected stock K-series O2 sensors read over **1.0 AF point rich** under heavy WOT load (richer than ~λ 0.88 / 13.0:1).
- **Check:** Never tune WOT fueling from uncorrected raw stock O2 voltage/AFR alone. Use `AF.Corr` or a calibrated aftermarket wideband.

## 4. Honda Knock Control Is Not Real-Time Engine Insurance
- **Trap:** Factory knock control tables operate primarily as long-term octane/retard adjustments rather than instantaneous protection against a dangerously over-advanced map.
- **Check:** Verify `K.Control` is floating normally (0.50–0.65 on pump gas, not pinned at 1.00) and abort/retard immediately anywhere `K.Count` increments or `K.Retard > 0°`.

## 5. FlashProManager "Compare Calibration" Cell Counts
- **Trap:** In **File → Compare Calibration**, when the `factory` column shows `differences`, the number in the tuned column is the **count of modified cells**—not a fuel, cam, or ignition value.
- **Check:** Cross-verify against `tools/fpdiff.py` reports and inspect the exact cells in FlashProManager before flashing.

## 6. Tight Rev-Limiter Recovery Gaps
- **Trap:** Raising `Rev limiter` while narrowing the recovery gap (e.g., 7600 / 7500 = 100 RPM gap vs. stock 7300 / 6800 = 500 RPM gap) makes the engine bounce off the limiter noticeably harder.
- **Check:** Flag any recovery gap < 200 RPM in diff reviews.

## 7. Missing Columns in CSV Logs Bypassing Filters
- **Trap:** If `Fuel Status` or `TPedal` is missing from a CSV export, naive parsers can silently average open-loop WOT rows into closed-loop fuel trims (`S.TRIM`/`L.TRIM`).
- **Check:** Fail closed—tag missing-column metrics as `UNPROVEN / NEEDS DATA` rather than guessing.
