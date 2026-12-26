# Community Landscape & Engagement Plan

This document tracks other open-source AI-assisted ECU tuning projects, working tuner communities, and concrete ways `fpcal-drift` can both learn from and contribute back to the ecosystem.

---

## 1. Related Open-Source Projects (GitHub)

### `VehraLabs/agent-tune`
- **URL:** https://github.com/VehraLabs/agent-tune
- **Platform / Stack:** KTuner (Python CLI + MCP server + agent skill, MIT License).
- **What it does:** Reads CSV logs, compares before/after pulls, proposes cell-level edits, writes a new `.kcl` plus a `.manifest.json`, and **never flashes the car**.
- **Takeaways for `fpcal-drift`:**
  - Closest philosophical twin in the Honda ecosystem.
  - Strong pattern for driving guides (`guide power|cruise|baseline|compare`) and deterministic cell-ID naming (`table-cam-rpm-load`).
- **Engagement opportunity:** Open a GitHub Discussion comparing CSV datalog normalization schemas and edit-manifest formats across KTuner and FlashPro so Honda tooling stays interoperable.

### `andy83-projects/nsp-mcp-server`
- **URL:** https://github.com/andy83-projects/nsp-mcp-server
- **Platform / Stack:** Haltech NSP MCP server + companion skill (`$haltech-nsp`).
- **What it does:** Exposes guarded calibration access with explicit clamp ranges, readback verification, audit records, and isolated-worker recovery.
- **Takeaways for `fpcal-drift`:**
  - Best safety-wording pattern found: explicitly documents **"What you must not assume"** (e.g., a range-clamped value can still be a terrible calibration, and a successful readback is not an approval to run the engine).
  - Directly inspired `docs/research/SAFETY_AND_LIMITS_CONTRACT.md`.

### `PCTestAdmin/ECU-Studio-AI`
- **URL:** https://github.com/PCTestAdmin/ECU-Studio-AI
- **Platform / Stack:** Offline-first AI-assisted calibration workbench (GPL-3.0, Python/PySide6) for Bosch/Siemens ECUs.
- **What it does:** Evidence-based map discovery and reversible edit layers; deliberately refuses "automatic Stage 1 tuning."
- **Takeaways for `fpcal-drift`:**
  - **Evidence Tier discipline:** Every finding must state what concrete evidence backs it (code reference, axis structure, or data pattern) rather than vague probabilities.
  - Directly inspired `docs/research/EVIDENCE_TIERS.md`.

### `rusefi/rusefi`
- **URL:** https://github.com/rusefi/rusefi
- **Platform / Stack:** Open-source ECU firmware/hardware with Lua scripting, wiki docs, forum, and active Discord.
- **Takeaways for `fpcal-drift`:**
  - Model for open-source tuning community norms: keep persistent research, logs, and issues on GitHub/forums (indexed and searchable) and use Discord for live troubleshooting.

---

## 2. Where Working Tuners & Builders Hang Out

| Community | Signal / Focus | Best Way to Engage |
| :--- | :--- | :--- |
| **`r/ECU_Tuning` (Reddit)** | Working tuners evaluating AI tooling. High trust for log crunching, fuel-trim deltas, and anomaly spotting; zero trust for blind "auto-tuning." | Share what already works and is provable (`fpdiff.py` + safety-gated `fplog.py`). Ask directly: *"What safety gates, edge cases, or log checks are we still missing?"* |
| **`r/CarHacking` (Reddit)** | Binary map parsing, reverse-engineering, definition files, Lua/Python tooling. | Post technical notes on FlashProManager Lua API quirks and axis-aware 3D diffing (`kind=4` resampling). |
| **rusEFI Discord & Forum** | Deep calibration fundamentals and open-source Lua/tooling standards. | Observe conventions for sharing reproducible logs and issue templates. |
| **K20a.org / Honda-Tech / AcuraZine** | Deepest archive of K-series mechanical realities (VTC limits, PTV clearance, injector dead-times, knock sensor behavior). | Cross-check platform notes in `docs/platforms/` before codifying any hardware limit. |

---

## 3. Public Framing Guidelines for `fpcal-drift`
When posting publicly or submitting issues/PRs elsewhere:
1. **Lead with observability and safety, not automation.** Describe `fpcal-drift` as: *"Open-source FlashPro `.fpcal` text exporter + diff/drift checker + safety-gated log analyzer (NOT an auto-tuner)."*
2. **Never claim the tool can tune a car unsupervised.**
3. **Share concrete fixtures and diffs** (e.g., `reports/` and synthetic CSV tests) so working tuners can critique real numbers instead of abstract promises.
