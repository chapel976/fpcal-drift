# Safety & Limits Contract

This document defines what `fpcal-drift` **cannot verify** and the **Phase -1 Pre-Flight Checklist** required before any log analysis or calibration review begins.

---

## 1. What This Tool Cannot Verify

No software script, Lua plugin, or AI agent analyzing `.fpcal` text exports and `.csv` datalogs can verify the following physical facts. **Do not assume a passing software check means the engine is mechanically safe to run:**

- **Audible or incipient detonation:** The tool cannot hear pinging/knock. Factory knock tables act as long-term octane/retard adjustments rather than real-time protection against an over-advanced map.
- **Mechanical timing & chain health:** Cannot confirm timing chain stretch, skipped teeth, or actual installed VTC gear travel.
- **True fuel octane & quality:** Cannot detect stale gas, mislabeled pump octane, or ethanol contamination.
- **Physical injector flow vs. calibration metadata:** Cannot verify that the physical injectors installed match the `Injector size` scalar or dead-time table in the `.fpcal`.
- **Exhaust / intake leaks:** Cannot detect pre-O2 exhaust leaks or post-MAF/MAP vacuum leaks that skew `AF.Corr` and fuel trims.
- **Compression, oil pressure, or valvetrain clearances:** Especially critical when commanding aggressive VTC cam angles on K-series engines (piston-to-valve clearance).
- **Readback != approval:** Confirming a diff matches a proposed edit list (or that FlashPro Compare counts match) only proves *what changed*—it does **not** prove the change is safe for the engine.
- **Range-clamped != safe:** A cell value sitting inside a sane numeric clamp can still be a bad calibration for a given RPM, load, cam angle, IAT, or octane.

---

## 2. Phase -1: Pre-Flight Hardware & Mechanical Checklist

Before running **Phase 0 (Knock Sensor Health)** on any vehicle, confirm and record the following in `docs/platforms/<vehicle>.md` (or the PR / tune log entry):

- [ ] **Engine code & displacement** (e.g., K24A2, K20A2, K20Z3)
- [ ] **Installed VTC gear physical limit** (e.g., stock 25° vs. 50° gear pinned to 40°)
- [ ] **Injectors installed** (part number, rated flow at base pressure, confirmed dead-time/voltage table source)
- [ ] **Intake / header / exhaust / intake manifold** (noting any RBC/RRC swap or cat removal)
- [ ] **Fuel octane & ethanol content** used for this log session
- [ ] **O2 / lambda source** (stock narrowband/AFR sensor using `AF.Corr` vs. calibrated aftermarket wideband)
- [ ] **Known mechanical state** (no active exhaust leaks, fresh plugs/gapping, normal oil level/pressure, no pending DTCs)
- [ ] **Ambient conditions recorded** (temp, elevation/baro)

If any safety-critical item above is **unknown** (especially installed VTC gear limit or injector spec), mark the review **`STOP — HARDWARE UNCONFIRMED`** and do not propose cam, fuel-scaling, or ignition edits.
