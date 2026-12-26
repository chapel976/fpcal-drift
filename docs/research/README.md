# Research & Reference Library (`docs/research/`)

This folder holds curated research, safety contracts, community benchmarks, and platform-agnostic tuning protocols for `fpcal-drift`.

## How to Use & Cite These Artifacts
When working inside `fpcal-drift` (manually or with an AI coding/tuning agent):
- Reference the specific markdown file path in PRs, `TUNES.md` entries, and code reviews (e.g., *"per `docs/research/SAFETY_AND_LIMITS_CONTRACT.md` §2"*).
- Keep **universal tuning physics/protocols** separate from **vehicle-specific hardware limits** (`docs/platforms/`).
- Treat every file here as a living engineering spec—update it when real datalogs, FlashProManager tests, or community feedback disprove an assumption.

## Contents
| Path | Purpose |
| :--- | :--- |
| `docs/research/COMMUNITY_LANDSCAPE.md` | Related open-source projects, tuning communities, and engagement plan. |
| `docs/research/SAFETY_AND_LIMITS_CONTRACT.md` | Explicit *"What This Tool Cannot Verify"* contract + Phase -1 pre-flight checklist. |
| `docs/research/EVIDENCE_TIERS.md` | Structured confidence tagging (`MEASURED`, `DERIVED`, `UNPROVEN / NEEDS DATA`). |
| `docs/research/REAL_WORLD_TRAPS.md` | Concrete Hondata FlashPro & K-series calibration gotchas verified from diffs and docs. |
| `docs/platforms/k24a2-cl9.md` | Vehicle-specific hardware profile and limits for the 2004–2008 Acura TSX (CL9 / K24A2). |
| `docs/protocols/DRIVING_GUIDE_TEMPLATE.md` | Repeatable driving and logging protocol (`baseline`, `cruise`, `wot`, `compare`). |
