# Repeatable Driving & Logging Guide

Use this template to record comparable FlashPro datalogs (`.csv` exports). Consistent pulls turn `UNPROVEN / NEEDS DATA` cells into `MEASURED` evidence.

## Universal Pre-Pull Conditions
- Engine fully warmed up: `ECT > 158°F (70°C)`.
- Match `IAT` within **±15°F** of the baseline pull.
- Same road grade (flat), same gear, same fuel tank/octane, same passenger/cargo weight where possible.
- Record **required columns**: `RPM`, `MAP/Load`, `TPedal`, `ECT`, `IAT`, `Fuel Status`, `S.TRIM`, `L.TRIM`, `AF.Corr` (or wideband λ), `IGN`, `K.Control`, `K.Count`, `K.Retard`, `CAM` (VTC).

---

## Log Types

### 1. `baseline` (Phase 0 Knock & Sensor Health)
- **Goal:** Confirm DTC-free operation, floating `K.Control` (0.50–0.65), and dynamic `IGN` advance (28°–32°+ climbing through 3,000–4,700 RPM).
- **Procedure:** Idle 1–2 min warm, then smooth moderate-throttle climb in 2nd/3rd gear from 2,500 to 5,000 RPM.

### 2. `cruise` (Phase 1 Closed-Loop Fueling)
- **Goal:** Populate steady-state low-cam cells (`S.TRIM` / `L.TRIM`).
- **Procedure:** Hold steady throttle at 2,000, 2,500, 3,000, 3,500, and 4,000 RPM in 3rd/4th gear for 5–10 seconds each. Avoid rapid pedal stabbing.

### 3. `wot` (Phase 1 WOT Fuel / Phase 2 VTC & VTEC / Phase 3 Ignition)
- **Goal:** Clean, repeatable wide-open-throttle data (`TPedal >= 95%`).
- **Procedure:** From ~2,500 RPM in 3rd gear (where safe and legal), smoothly apply 100% throttle and pull to target RPM (short-shift or abort immediately if knock count increments or engine feels abnormal).
- **Cooldown:** Cruise gently 1–2 minutes between pulls so `IAT` returns within ±15°F.

### 4. `compare` (Before / After Verification)
- **Goal:** Validate one isolated change at a time.
- **Procedure:** Repeat the exact same gear, RPM window, and `IAT`/`ECT` band as the prior log so `fplog.py` compares apples to apples.
