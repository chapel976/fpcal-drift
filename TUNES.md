# Tune log

One entry per tune, newest last. The diff shows what moved; fill in why and how the car responded.
Counts are cells changed against the previous tune, as FlashPro Compare reports them.
Current hardware setup and mod history live in [vehicle/Acura TSX Honda Accord CL9 06-08/spec.md](<vehicle/Acura TSX Honda Accord CL9 06-08/spec.md>).

## VTC Hardware Status
- **Currently installed:** stock **25°** VTC gear.
- **On hand (NOT yet installed):** **50°** VTC gear pinned to **40° max** (to prevent high-RPM PTV interference on K24A2).
- **Rule:** Do **NOT** flash `45tune`, `45tune-rbc`, or `supercharger` on the stock 25° gear (all three command up to **45°** in `Cam angle high`, and `supercharger` also commands up to **45°** in `Cam angle low`). Even after installing the pinned gear, do **NOT** command >40° in `Cam angle low` / `Cam angle high`.

## factory
- Source: Hondata stock calibration shipped with the software (`TSX-07-1-MT`).
- Export: `exports/factory.full_export.txt`

## tuned (previous: factory)
- Source: Hondata starting calibration (`TSX-07-2-Tuned` — Injen CAI, Hondata intake manifold gasket, stock 25° VTC wheel).
- Export: `exports/tuned.full_export.txt` | Report: `reports/factory_vs_tuned.txt`
- Scalars: VTEC rpm window 6000 -> 4600, Rev limiter 7300 -> 7600, Rev limiter recover 6800 -> 7500, second coolant temperature sensor for fan control yes -> no.
- Tables: Fuel low 1479, Fuel high 1999, Ignition high 910, WOT lambda adjustment low 12, Cam angle low 260, Cam angle high 260, VTEC window pressure 5, Overrun fuel cut delay 5, VTEC window pressure Load Index 3 (Compare name).
- Also changed, not listed by Compare: Cam angle index low and high (3 cells each).
- Why / results: _fill in_

## 45tune (previous: tuned)
- Source: Hondata starting calibration (`TSX-07-5-InjenCAIHytechHeader` — 04-05 TSX Injen CAI, 06 TSX intake cam, Hytech header and exhaust, 45° VTC wheel).
- Export: `exports/45tune.full_export.txt` | Report: `reports/tuned_vs_45tune.txt`
- Scalars: VTEC rpm window 4600 -> 4000, Speed limiter speed 228 -> 483 kph.
- Tables: Fuel low 1998, Fuel high 2000, Ignition high 210, Knock ignition limit high 826, Knock retard high 156, Cam angle low 260, Cam angle high 260, VTEC window pressure 1, VTEC window pressure Load Index 3, Overrun injector restart rpm (cut) 2 and (recover) 2, Overrun cutoff MAP low cam (cut) 4 and (recover) 4.
- First tune where the knock tables differ from factory. Commands up to **45°** in `Cam angle high` (unsafe on stock 25° gear).
- Why / results: _fill in_

---

## Hondata Base Library Reference Exports (DO NOT FLASH BLINDLY)

All 10 exports below parsed cleanly (`tables=187 | cells=16777 | errors=0 | warnings=0`) and were committed/pushed as `3eaefee`.

### 04-05-stock (vs: factory)
- Source: `TSX-07-2-2004-2005-stock` (04-05 TSX basemap).
- Export: `exports/04-05-stock.full_export.txt` | Report: `reports/factory_vs_04_05_stock.txt`
- Totals: **19 changed** (8 scalars, 11 tables).
- Scalars: VTEC rpm window 6000 -> 4900, Rev limiter 7300 -> 7600, Rev limiter recover 6800 -> 7500; disables Second ECT sensor, Use second ECT for fan control, EVAP VSV (P0498/P0499), EVAP leak (P0455-P0457), and Thermostat check (P0128) (all 1 -> 0).
- Notes: Max cam angle is 25°, with base `tuned`-style VTEC/cam/fuel/ignition edits. **Reference only**—do not flash blindly onto a street 2008 CL9 because it disables 06–08-only second-ECT and emissions/thermostat checks.

### 45tune-rbc (vs: 45tune)
- Source: `TSX-07-5-InjenCAIHytechHeaderRBCIntake` (same bolt-ons as `45tune` + RBC intake manifold).
- Export: `exports/45tune-rbc.full_export.txt` | Report: `reports/45tune_vs_45tune_rbc.txt`
- Totals: **8 changed** (1 scalar, 7 tables).
- Scalars: VTEC rpm window 4000 -> 3600.
- Tables:
  - `VTEC rpm window index[1]` 3000 -> 3600; `VTEC window pressure` 3/5 points (`[3600, 4000, 4500, 5000, 7200]` RPM = `[0.95, 0.93, 0.9, 0.7, 0]` vs `45tune` `[0.9, 0.95, 0.9, 0.7, 0.7]`).
  - `Fuel low` 1,730/2,000 cells (`max +2868`, `mean +172.2`, avg `1.030x`, range `0.909–1.226x`); `Fuel high` 1,969/2,000 cells (`max -1588`, `mean -50.6`, avg `0.992x`, range `0.913–1.084x`).
  - `Cam angle low` 260/400 cells (`max -9°`, `mean -1.33°`, peak lowered `40° -> 35°`); `Cam angle high` 260/400 cells (`max +14°`, `mean -0.15°`, **still peaks at 45°**).
  - `Overrun fuel cut delay` 20 -> 0 ms across all 5 gears.
  - Zero ignition or knock table edits vs `45tune`.
- Safety: **DO NOT FLASH** on stock 25° VTC gear (commands up to 45° high cam).

### supercharger (vs: factory)
- Source: `TSX-07-7-Supercharger` (04-05 TSX Injen CAI, Hytech header/exhaust, 45° VTC wheel, CT supercharger 3.2" pulley, CT 520cc injectors).
- Export: `exports/supercharger.full_export.txt` | Report: `reports/factory_vs_supercharger.txt`
- Totals: **32 changed** (6 scalars, 26 tables).
- Scalars: VTEC rpm window 6000 -> 3500, Rev limiter 7300 -> 7600, Rev limiter recover 6800 -> 7500, Speed limiter speed 228 -> 483, Use MAP to determine WOT 0 -> 1, Use second ECT for fan control 1 -> 0.
- Key table changes:
  - `MAP WOT determination pressure` raised +0.10 across 6/7 RPM bins (2000+ RPM); `VTEC rpm window index` `[3600, 4000, 4500, 5000, 7200]` with `VTEC window pressure` flat at `1.1` (+0.98 vs factory).
  - `Injector opening time` matches `ct520` (`+442` max / `+319.6` mean); `Fuel low` (1,999/2,000, `max +5014`), `Fuel high` (2,000/2,000, `max +4361`), `WOT lambda adjustment low` (192/400).
  - `Ignition low` retarded up to -20° (1,164/2,000, `mean -6.74°`), `Ignition high` up to -3° (1,083/2,000, `mean -0.53°`).
  - `Knock ignition limit low/high` raised (`+17.5°` / `+10°` max), `Knock retard low/high` reduced (`-4°` max), `Knock sensitivity low/high` desensitized (`+20` / `+22` max).
  - VTC axes shifted to `[0, 10, 25, 40, 50]`; **both** `Cam angle low` (`max +25°`) and `Cam angle high` (`max +45°`) peak at **45°**.
  - `Target throttle plate` softened (195/225, `max -18.3`, `mean -4.66`); `Idle speed (normal)` lowered at warm ECT (`900/780 -> 750 RPM`); `Overrun fuel cut delay` 120 -> 20 ms; `Overrun injector restart rpm (cut/recover)` -200 RPM at 75–80°C; `Overrun cutoff MAP low cam (cut/recover)` -0.05.
- Safety: **DO NOT FLASH** on NA / stock 25° VTC gear.

### Injector-Only Calibrations (`rdx410`, `ct520`, `dw450`–`dw1300`)

> **Important Warning — Dead-Time Only:** None of the injector calibration exports change `Injector size` (`310`), `Injector flow for fuel economy calc` (`46015`), or `Injector flow for dash` (`321.5`), nor do they rescale `Fuel low`/`Fuel high` for injector flow rate. The **only** injector-specific modification stored in these exports is **`Injector opening time` (dead-time / battery offset)**. Do **not** assume flashing these files alone properly scales fuel delivery for larger injectors—verify injector flow scaling in FlashProManager before starting or driving.

| Calibration | Export / Report (vs `factory`) | Base Map | Total Changed (Scalars / Tables) | `Injector size` | 6 V | 8 V | 10 V | 12 V | 16 V | Δ vs `factory` (max / mean) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `factory` | `exports/factory.full_export.txt` | `factory` | baseline | 310 | 3262 | 2080 | 1442 | 1090 | 682 | baseline |
| `rdx410` | `exports/rdx410.full_export.txt` / `reports/factory_vs_rdx410.txt` | `factory` | 1 (0 / 1) | 310 | 3504 | 2184 | 1558 | 1164 | 744 | +242 / +119.6 (voltage-shaped) |
| `ct520` | `exports/ct520.full_export.txt` / `reports/factory_vs_ct520.txt` | `factory` | 1 (0 / 1) | 310 | 3704 | 2384 | 1758 | 1364 | 944 | +442 / +319.6 (`rdx410` + 200 uniform) |
| `dw450` | `exports/dw450.full_export.txt` / `reports/factory_vs_dw450.txt` | `tuned` (+2nd ECT fan=1) | 15 (3 / 12) | 310 | 3494 | 2312 | 1674 | 1322 | 914 | +232 / +232.0 (uniform offset) |
| `dw600` | `exports/dw600.full_export.txt` / `reports/factory_vs_dw600.txt` | `tuned` (+2nd ECT fan=1) | 15 (3