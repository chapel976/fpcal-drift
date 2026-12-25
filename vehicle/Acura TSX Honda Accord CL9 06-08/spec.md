# Vehicle Spec Sheet — 2008 Acura TSX 6MT (CL9)

Tracks current hardware, baseline mileage, known mechanical limits, and future mod iterations so every calibration in [TUNES.md](../../TUNES.md) maps to an exact physical setup.

---

## Snapshot

| Field | Value |
| --- | --- |
| **Year / Make / Model** | 2008 Acura TSX (CL9) |
| **Transmission** | 6-speed manual (6MT) |
| **Engine** | K24A2 (stock internals, `RBB` head, notable 06–08 OE camshafts) |
| **Mileage** | 170,000 mi |
| **ECU / Tuning Hardware** | Hondata FlashPro (non-CARB / Race) |
| **Fuel** | 93 octane pump gas |
| **Wideband O2** | None (stock primary O2 only — use `AF.Corr` for open-loop WOT) |

---

## Current Setup (Installed)

### Engine & Valvetrain

- **Block / Head:** Stock K24A2 (unopened, factory internals)
- **Camshafts:** Stock 2006–2008 OE K24A2 camshafts
- **VTC Gear:** Stock **25°** VTC gear
- **Oil Pump:** Stock K24A2 balance-shaft oil pump (keep rev limit ≤ 7,800 RPM)

### Fueling & Ignition

- **Injectors:** Stock OE injectors
- **Fuel Pump:** Stock OE fuel pump
- **Spark Plugs:** New (replaced within the last 3,000 miles)

### Intake & Exhaust

- **Intake / Filter:** Drop-in air filter (stock airbox)
- **Header:** Stock OE header
- **Catalytic Converter:** New catalytic converter
- **Cat-Back Exhaust:** Revel Medallion Touring-S (60mm)

### Tuning / Electronics

- **FlashPro:** Non-CARB (Race)
- **Active Tune:** OE ECU / stock calibration (no tune currently flashed)

---

## Parts on Hand (Not Yet Installed)

| Part | Notes / Safety Limit |
| --- | --- |
| **50° VTC gear (pinned to 40° max)** | Pinned to prevent high-RPM piston-to-valve (PTV) interference on K24A2. Even after install, do **not** command `>40°` in `Cam angle low` / `Cam angle high`. |

---

## Hardware Guardrails

- **VTC limit (current):** Stock 25° gear is installed — do **not** flash `45tune` or command `>25°` until the pinned 40° gear is installed.
- **VTC limit (after swap):** Hard cap at **40°** max.
- **Rev limit ceiling:** Keep rev cut **≤ 7,800 RPM** on the stock balance-shaft oil pump (no K20A2 oil pump swap).
- **Re-fueling reminder:** Any breathing mod (intake, header, exhaust, cat) or `≥5°` VTC cam shift changes VE — re-verify Phase 1 fueling before advancing ignition.

---

## Mod & Maintenance Log

Add a row whenever hardware changes so datalogs and tune revisions stay traceable.

| Date | Mileage | Change | Category | Notes / Tune Impact |
| --- | --- | --- | --- | --- |
| _Baseline_ | ~167,000–170,000 mi | New spark plugs (within last 3,000 mi) | Ignition | Fresh ignition baseline |
| _Baseline_ | 170,000 mi | Drop-in air filter | Intake | Minor airflow change; verify trims/lambda |
| _Baseline_ | 170,000 mi | Revel Medallion Touring-S (60mm) | Exhaust | Free-flowing cat-back; verify VE/fueling |
| _Baseline_ | 170,000 mi | New catalytic converter | Exhaust | Fresh baseline catalyst efficiency |
| _TBD_ | _TBD_ | _Next mod (e.g., 40°-pinned VTC gear install)_ | Valvetrain | Re-verify Phase 1 fueling after install |
