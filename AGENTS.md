# AGENTS.md — Acura TSX (CL9 / K24A2) FlashPro Tuning Repository

This repository tracks Hondata FlashPro calibration exports (`.fpcal` text dumps), Lua exporter scripts (`plugin/fpcal_inspector/main.lua`), Python diff/log parsers (`tools/fpdiff.py`, `scripts/fplog.py`), and datalog reviews for a **2008 Acura TSX 6MT (CL9, K24A2)**.

## 1. Core Skill & Workflow Integration

Whenever a task involves reviewing a datalog (`.csv` / `.fpdl` export), comparing calibration revisions (`.fpcal` text exports), checking knock sensor health, or proposing tune edits, **always follow the `flashpro-tegiwa-tune` skill rules**:

1. **Human-in-the-loop only.** Never claim to flash the ECU or generate binary `.fpcal` files directly. Every proposed change must be reviewed, applied, and flashed by the human inside Hondata FlashProManager.
1.5. **Pre-Flight Contract (Phase -1).** Per `docs/research/SAFETY_AND_LIMITS_CONTRACT.md`, this tool **cannot** hear detonation, verify mechanical timing/chain stretch, confirm true fuel octane, validate physical injector flow, or detect exhaust/vacuum leaks. Readback/Compare matches prove *what changed*—never that a calibration is safe to run. Before Phase 0, confirm the hardware profile matches `docs/platforms/k24a2-cl9.md` (if installed VTC gear limit or injector spec is unconfirmed, output **`STOP — HARDWARE UNCONFIRMED`**).
2. **Hard Safety Gate first (Phase 0).** Before recommending *any* fuel, cam, or ignition edit, verify:
   - No active/pending **DTC P0325**.
   - `K.Control` is floating normally (**0.50–0.65** on pump gas), not pinned at **1.00 / 100%**.
   - `IGN` advances dynamically under moderate load (**28°–32°+** climbing through 3,000–4,700 RPM), not stuck in fail-safe.
   - Engine is up to temp (`ECT > 158°F / 70°C`) and `IAT` is within **±15°F** of the baseline pull.
   - If any check fails, output **STOP** and do not propose timing or cam changes.
3. **Strict Tegiwa Step Order (never skip ahead):**
   - **Phase 1 — Fueling & Lambda:** Dial `Fuel low`, `Fuel high`, and `WOT lambda adjustment low` within **±3%** of target using `S.TRIM`/`L.TRIM` (closed-loop) and **`AF.Corr`** or a calibrated wideband (open-loop WOT).
   - **Phase 2 — VTC & VTEC Crossover:** Sweep/bracket `Cam angle low`, `Cam angle high`, `VTEC rpm window`, and `VTEC window pressure` in **±5°** coarse / **±2°** fine steps. Re-verify Phase 1 fueling after any hardware change or ≥5° cam shift.
   - **Phase 3 — Ignition Timing:** Step `Ignition high` / `Ignition low` by **≤ +1.0°** per street revision. Abort and retard **-1° to -2°** anywhere `K.Count` increments or `K.Retard > 0°`. Stop advancing when gains fall within noise (≤ 0.5%).

If your agent environment supports local skill files, place a copy of `SKILL.md` at `agents/skills/flashpro-tegiwa-tune/SKILL.md` (or `.claude/skills/flashpro-tegiwa-tune/SKILL.md`) so it loads automatically.

---
## 1.5 First-Principles Engine Physics (VE, Speed-Density & Target Lambda)

Use these principles to reason about **why** a table change works—not just which cell moved:

### 1. Speed-Density & Volumetric Efficiency (VE)
Honda K-series ECUs on FlashPro primarily calculate airflow using **Speed-Density** (MAP sensor + RPM + IAT + ECT), not just raw airflow volume:
- **Air Mass Formula:** `Air Mass ∝ (Displacement × MAP × VE) / IAT`
  - **MAP (Manifold Absolute Pressure):** Measures air density/pressure inside the intake plenum (load axis).
  - **IAT (Intake Air Temperature):** Hotter air is less dense (fewer oxygen molecules per liter). The ECU applies IAT compensation; heat-soaked pulls distort comparisons.
  - **VE (Volumetric Efficiency):** How effectively the cylinder fills with air compared to its geometric displacement at a given RPM, cam lobe, and VTC angle.
- **In FlashPro, the Fuel Tables (`Fuel low` / `Fuel high`) ARE your VE map.**
  - When you bolt on a better intake/header/exhaust, shift VTEC crossover, or advance VTC cam angle, you **physically increase VE**—the engine pumps more air at the same MAP and RPM.
  - Because more air enters the cylinder while the fuel table stays the same, **the mixture leans out**. That is why Phase 1 (Fuel) must always be re-verified after any hardware change or ≥5° VTC cam shift.

### 2. VTC Cam Angle, Overlap & VE Shape
- Advancing the intake cam (`Cam angle low` / `high`) changes **valve overlap** and **intake valve closing (IVC)** timing:
  - **Below VTEC (low cam):** High advance does not always equal higher VE; excessive overlap or early IVC can hurt low-RPM scavenging and midrange torque.
  - **Just after VTEC crossover:** Maximum intake advance typically fills cylinders best as intake runner velocity builds.
  - **High RPM (6,500–7,600 RPM):** Retarding the intake cam back toward ~25° prevents excessive reversion/late filling losses so VE holds up to redline.

### 3. Target Lambda & AFR Physics (Stoichiometric vs. Power)
Always reason in **Lambda (λ)** first (fuel-independent), and convert to gasoline AFR (`AFR = λ × 14.7`) only when helpful:

| Operating Region | Target Lambda (λ) | Gasoline AFR | Physics / Why |
| :--- | :--- | :--- | :--- |
| **Idle / Cruise (Closed-Loop)** | **1.00** | 14.7:1 | Ideal stoichiometric burn for fuel economy and 3-way catalytic converter efficiency (`S.TRIM` + `L.TRIM` ≈ 0%). |
| **Light-to-Mid Load Transition** | **0.95 – 1.00** | 14.0 – 14.7:1 | Smooth tip-in without hesitation; transitions seamlessly toward open-loop enrichment. |
| **WOT Naturally Aspirated (Peak Torque/Power)** | **0.85 – 0.88** | 12.5 – 12.9:1 | **Lean Best Torque (LBT)** zone for pump gas NA K-series—burns fastest for peak cylinder pressure without overheating exhaust valves or inducing knock. |
| **High-RPM / High-Heat Safety Margin** | **0.83 – 0.85** | 12.2 – 12.5:1 | Slight extra fuel cools the combustion chamber via latent heat of vaporization, widening knock margin at redline. |

- **Why Fuel Error Correction Works:** `New Fuel Value = Old Fuel Value × (Measured λ / Target λ)`. If the engine reads λ 0.92 when targeting λ 0.86, it needs `0.92 / 0.86 = 1.07` (**+7% fuel**).
- **Sensor Reality:** Never chase target lambda below 0.88 using an *uncorrected* stock K-series primary O2 sensor—use **`AF.Corr`** or a calibrated aftermarket wideband.

### 4. Ignition Timing & MBT (Minimum Timing for Best Torque)
- Combustion takes a finite time (milliseconds) to reach peak cylinder pressure (ideal peak pressure is roughly **12°–15° ATDC**).
- As **RPM rises**, the crank rotates more degrees in those same milliseconds → generally requires *more* ignition advance.
- As **VE/load rises** (higher cylinder density + richer mixture near λ 0.86), flame speed *increases* → generally requires *less* ignition advance than light-load cruise.
- **MBT vs. Knock Limit:** On pump gas, stop advancing when acceleration gains drop into noise (≤ 0.5%) **or** when knock appears—adding timing past MBT only raises peak pressure/heat and triggers knock without making more torque.

### 5. FlashPro Sensor & ECU Logic Rules
- **`Fuel Status` Filtering:** Only evaluate `S.TRIM`/`L.TRIM` when `Fuel Status == 2` (closed loop). Use `AF.Corr` or wideband only when `Fuel Status == 4` (open loop, driving conditions). Discard `1` (warm-up) and **STOP** on `8` (error).
- **Hidden Ignition Compensations:** Base `Ignition low/high` values are modified by IAT (normally applied to the knock ignition limit table), ECT (cold/overheat), EGR (12–25% part throttle), and throttle tip-in retard.
- **Knock Limit vs. MBT:** The ECU only retards timing when the dynamic **Knock Ignition Limit** is *below* the base (MBT) ignition value. After a fresh flash, expect `K.Control` to start elevated and gradually decrease during steady cruising.
- **False Knock & `K.Count`:** `K.Count` increments per cylinder whenever knock-like noise is detected and is **not** affected by changing knock sensitivity tables. Account for exhaust header/mechanical noise before blaming combustion knock.
- **Shared Indexes:** Fuel, ignition, and knock tables share Load/RPM indexes (cam angle tables have their own). Load indexes are shared across low/high cams; RPM indexes are not. Never propose re-indexing mid-tune unless necessary.

### 6. Extra FlashPro Hardware & Calibration Rules
- **VTC High-Cam Shape (NA):** Better breathing (intake/header/exhaust) generally wants more advance just after VTEC engagement until ~6,500–7,000 RPM, then retarding back toward ~25° at redline. Never suggest locking the intake cam to a single angle.
- **Knock Table Directionality:** Higher values in `Knock sensitivity` *reduce* sensitivity (quieting noisy headers/cams); lower values *increase* sensitivity. Lower load columns (6 and below) in `Knock retard` have little effect when `Knock ignition limit` sits well above MBT timing. Always adjust main ignition tables if raising `Knock ignition limit`.
- **Pre-Flash Hardware Gate:** Remind the human to verify stable battery voltage (>12.5V) and solid OBD2 connection before flashing. A rapidly blinking Power LED signals a power drop or boot-loop—do not attempt to flash or recover on a weak battery.

### 7. Additional Hondata Manual Guardrails
- **Low-Cam RPM Limit:** When raising the VTEC point to tune low-cam tables, **never rev above 7,000 RPM** on the low cam (risk of lost motion assembly float and spring retainer damage); 6,500 RPM is sufficient.
- **VTC Tuning Shortcut:** Start VTC sweeps at the **30° cam angle** table (typically peak power), then copy those fuel/ignition tables to adjacent cam angles as a baseline. Prefer **row-level fuel edits** so part-throttle stays aligned with WOT.
- **Live Tuning RAM Behavior:** On VTC engines, Live Tuning only fits 2–3 major tables in ECU RAM. Cycling the ignition reverts RAM to the last uploaded flash unless Live Tuning is connected. Always disable Live Tuning and re-upload before normal street driving.
- **Idle Ignition Range:** Expect `IGN` to swing between **-10° and +15° at idle**—the ECU uses timing to stabilize idle speed. Do not flag this as knock retard or fail-safe.
- **Flashing Window:** Flashing takes ~90 seconds. Never interrupt USB/OBD2 power; an interrupted flash leaves the ECU in Recovery Mode (no-start until re-flashed).
- **CARB vs. Race Hardware:** Note whether the FlashPro is `CARB` (rejects non-CARB calibrations) or `Race`.

### 8. K24A2 Mechanical & Hardware Limits (Humble Performance Guide)
- **Oil Pump / Rev Limit Ceiling:** Stock K24A2 engines use a balance-shaft oil pump prone to failure at high RPM. **Never propose raising the rev limiter above 7,800 RPM** unless the user confirms a K20A2 oil pump swap has been installed. (Your current `7,600 RPM` cut sits just under this safe ceiling.)
- **VTC Gear Hardware Status & Limit:**
  - **Currently installed:** stock **25°** VTC gear.
  - **On hand (NOT yet installed):** **50°** VTC gear **pinned to 40° max** (to prevent high-RPM piston-to-valve interference on K24A2).
  - **Rule:** **Do NOT flash `45tune`** on the stock 25° gear (it commands up to 45°), and even after installing the pinned gear, **never command above 40°** in `Cam angle low` / `Cam angle high`.
- **06–08 K24A2 Spec:** 2006–2008 K24A2 engines have the more desirable factory camshaft design and dual-cam VTEC (`RBB` head), with strong bolt-on + E85 NA potential (240+ HP).
- **Bottom-End Torque Limit (Future FI):** Stock K24A2 internals can support **500–600 HP**, but keep **WTQ under 500 lb-ft** to protect the factory connecting rods.

### 9. Daily Drivability & Street Calibration Guardrails

- **Smooth Traffic & Part-Throttle Behavior (No Twitchy Tip-In):**
  - Keep `Target throttle plate` (lower pedal rows) and `Throttle tip in retard` close to stock so creeping and shifting in 1st/2nd gear in traffic remain linear and predictable.
  - Keep `VTEC window pressure` properly load-gated (e.g., ~65–75+ kPa) even when lowering `VTEC rpm window` (~4,500–4,800 RPM), so VTEC never engages during light-load cruising or mild traffic acceleration.
  - Keep `Cam angle low` moderate at idle/cruise and `Ignition low` conservative for smooth, surge-free part-throttle drivability.
- **Strict No "Pops and Bangs" Rule:**
  - Never add overrun crackle/pop-and-bang modifications (no negative/retarded overrun ignition timing cells and no extended overrun fuel delays intended to ignite fuel in the exhaust). Preserve clean catalytic converter operation and crisp fuel cut on deceleration.
- **Rev-Hang Reduction (Approved Drivability Enhancement):**
  - Removing rev hang is an explicit goal for clean 6MT shifts:
    - Disable `Overrun throttle opening enabled` (or set `Minimum throttle opening compensation` to `-100%`) in `Parameters -> Throttle` so the throttle blade shuts promptly on lift-off.
    - Set `Overrun fuel cut delay` (`Parameters -> Fuel`, by gear) to **20–50 ms**—fast enough to eliminate rev hang cleanly without causing light-throttle on/off bucking.
    - Ensure Phase 1 closed-loop fuel trims (`S.TRIM` + `L.TRIM`) stay within **±3–5%**, as excessive trims mimic rev hang.

---

## 2. Repository Conventions & File Map

| Path / Pattern | Purpose | Agent Rules |
| :--- | :--- | :--- |
| `plugin/fpcal_inspector/main.lua` | FlashProManager Lua plugin (`fpcal_inspector`) that exports `.fpcal` tables to diffable text. | Must expose global `main()` **and** `return { main = main }`. |
| `exports/*.txt` | Text dumps generated by `plugin/fpcal_inspector/main.lua` from `.fpcal` files (187 tables total, including 3D `kind=4` cam-indexed maps). | **Do not read entire raw exports into context.** Diff only modified tables or target sections (`[001]`–`[058]` scalars, fuel, ignition, VTC, knock). |
| `logs/*.csv` | Exported datalogs from FlashProManager (`File -> Export Datalog`) or Car Scanner Pro. | Filter for steady `ECT`, matched `IAT`, and `TPedal >= 95%` when evaluating WOT pulls. |
| `tools/fpdiff.py` | Compares two calibration text exports (`factory` vs. revision) or tracks multi-revision drift. | Use this for cell-level diffs instead of pasting full tables. |
| `scripts/fplog.py` | Parses FlashPro CSV datalogs and prints Safety Gate metrics + bin averages. | Run before analyzing a new log. |
| `docs/research/` | Curated community research, safety contract (`SAFETY_AND_LIMITS_CONTRACT.md`), evidence tiers (`EVIDENCE_TIERS.md`), and verified FlashPro/K-series traps (`REAL_WORLD_TRAPS.md`). | Read and cite these paths in PRs, `TUNES.md`, and log reviews. |
| `docs/platforms/k24a2-cl9.md` | Vehicle-specific hardware status and mechanical limits (kept separate from universal tuning physics). | Update when hardware changes (e.g., installing the pinned 40° VTC gear). |
| `docs/protocols/DRIVING_GUIDE_TEMPLATE.md` | Repeatable logging protocol (`baseline`, `cruise`, `wot`, `compare`). | Reference when requesting follow-up pulls for `UNPROVEN / NEEDS DATA` cells. |

---

## 3. FlashProManager Gotchas & Data Rules

Agents working in this repo must account for these platform quirks:

- **Compare Calibration cell counts:** In FlashProManager's built-in **Compare Calibration** window, when the `factory` column says `differences`, the number in the tuned column is the **count of modified cells**—not an ignition or fuel value.
- **3D Table Indexing (`kind=4`):** Core maps (`Fuel low/high`, `Ignition low/high`, `Knock ignition limit low/high`) are 20×20×5 arrays indexed as `t:value(load_col, rpm_row, cam_idx)` across 5 VTC cam angles (`0°, 10°, 20°, 30°, 40°`).
- **Lua Plugin Modal Dialogs:** Never trigger blocking `ShowMessage()` popups inside `OnCalibrationOpen`; keep extraction logic runnable from `main()` via the global `Calibration` object.
- **Stock O2 Sensor Accuracy:** Never tune WOT fueling solely from the uncorrected stock O2 sensor reading richer than lambda 0.88 (13.0:1); stock K-series sensors read over 1.0 AF point rich under heavy load. Always use `AF.Corr` or an aftermarket wideband.
- **Honda Knock Control Behavior:** Factory knock tables act as long-term octane/retard adjustments rather than real-time protection against an over-advanced map. Never rely on the knock sensor to save aggressive timing.
- **Injector Base Calibrations (Dead-Time Only):** Per `docs/research/REAL_WORLD_TRAPS.md`, some Hondata base injector calibrations modify **injector dead-time / latency** tables without changing the `Injector size` scalar. Always inspect both `Injector size` and latency/dead-time tables when diffing injector calibrations.

---

## 4. Required Output Format for Tune & Log Reviews

Every analysis or PR review touching a calibration revision must include these 4 sections:

1. **Safety & Data Quality Verdict:** `PASS` / `CAUTION` / `STOP` with exact values for `ECT`, `IAT delta`, `K.Control`, `K.Count`, and `K.Retard`.
2. **Current Phase:** **Phase 1 (Fuel)**, **Phase 2 (VTC/VTEC)**, or **Phase 3 (Ignition)**.
3. **Isolated Proposal (1 variable at a time) + Evidence Tier:** Tag each finding strictly as **`MEASURED`**, **`DERIVED`**, or **`UNPROVEN / NEEDS DATA`** (per `docs/research/EVIDENCE_TIERS.md`). Give exact FlashPro table name(s), RPM/MAP cell range, proposed delta, and plain-English rationale tied to the log trace. Do **not** propose edits for `UNPROVEN / NEEDS DATA` cells—request the specific pull from `docs/protocols/DRIVING_GUIDE_TEMPLATE.md` instead.
4. **Verification Test Plan:** Gear, RPM window, target ECT/IAT range, and pass/fail criteria for the next pull.
