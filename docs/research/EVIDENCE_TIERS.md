# Evidence Tiers & Confidence Contract

Inspired by `PCTestAdmin/ECU-Studio-AI`, every finding produced by `fplog.py`, `fpdiff.py`, or an AI tuning review must be tagged by **evidence type**—never vague prose or guesses.

---

## Tier Definitions

| Tier Tag | Criteria | Allowed Action |
| :--- | :--- | :--- |
| **`MEASURED`** | Directly observed in a valid datalog or calibration export with sufficient sample support (e.g., ≥ 5 steady-state samples in the target RPM/load bin, matched `ECT > 158°F / 70°C`, `IAT` within ±15°F of baseline, required columns present). | May justify a Phase 1/2/3 review proposal within hard step limits. |
| **`DERIVED`** | Calculated deterministically from `MEASURED` inputs using documented formulas (e.g., `New Fuel = Old Fuel × (Measured λ / Target λ)`, physical resampling deltas in `tools/fpdiff.py`). | Must show the formula and cite the exact `MEASURED` inputs used. |
| **`UNPROVEN / NEEDS DATA`** | Insufficient sample count (< 5 hits), missing required columns (e.g., `Fuel Status`, `TPedal`), unverified units (°F vs. °C), high IAT drift, or extrapolated outside logged cells. | **Do not propose edits** for these cells. Output the specific driving pull needed to collect data instead. |

---

## Required Review Format

Every finding block in a tune/log review should state:
1. **Tier:** `MEASURED` / `DERIVED` / `UNPROVEN / NEEDS DATA`
2. **Source:** Exact file path + table/column/cell range (e.g., `logs/pull01.csv`, `Ignition high` `[cam=30°, rpm=5000-5500, load=col 9-10]`)
3. **Rationale:** One plain-English sentence tied strictly to the numbers above.
