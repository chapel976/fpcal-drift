# Tune log

One entry per tune, newest last. The diff shows what moved; fill in why and how the car responded.
Counts are cells changed against the previous tune, as FlashPro Compare reports them.
Current hardware setup and mod history live in [vehicle/Acura TSX Honda Accord CL9 06-08/spec.md](<vehicle/Acura TSX Honda Accord CL9 06-08/spec.md>).

## VTC Hardware Status
- **Currently installed:** stock **25°** VTC gear.
- **On hand (NOT yet installed):** **50°** VTC gear pinned to **40° max** (to prevent high-RPM PTV interference on K24A2).
- **Rule:** Do **NOT** flash `45tune` on the stock 25° gear, and even after installing the pinned gear, do **NOT** command >40° in `Cam angle low` / `Cam angle high`.

## factory
- Source: Hondata stock calibration shipped with the software.
- Export: `exports/factory.full_export.txt`

## tuned (previous: factory)
- Export: `exports/tuned.full_export.txt` | Report: `reports/factory_vs_tuned.txt`
- Scalars: VTEC rpm window 6000 -> 4600, Rev limiter 7300 -> 7600, Rev limiter recover 6800 -> 7500, second coolant temperature sensor for fan control yes -> no.
- Tables: Fuel low 1479, Fuel high 1999, Ignition high 910, WOT lambda adjustment low 12, Cam angle low 260, Cam angle high 260, VTEC window pressure 5, Overrun fuel cut delay 5, VTEC window pressure Load Index 3 (Compare name).
- Also changed, not listed by Compare: Cam angle index low and high (3 cells each).
- Why / results: _fill in_

## 45tune (previous: tuned)
- Export: `exports/45tune.full_export.txt` | Report: `reports/tuned_vs_45tune.txt`
- Scalars: VTEC rpm window 4600 -> 4000, Speed limiter speed 228 -> 483 kph.
- Tables: Fuel low 1998, Fuel high 2000, Ignition high 210, Knock ignition limit high 826, Knock retard high 156, Cam angle low 260, Cam angle high 260, VTEC window pressure 1, VTEC window pressure Load Index 3, Overrun injector restart rpm (cut) 2 and (recover) 2, Overrun cutoff MAP low cam (cut) 4 and (recover) 4.
- First tune where the knock tables differ from factory.
- Why / results: _fill in_
