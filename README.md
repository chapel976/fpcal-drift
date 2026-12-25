# fpcal-drift

Export proprietary Hondata FlashPro `.fpcal` calibrations into deterministic, diff-ready plain text, pair Lua exports with FlashProManager's built-in **Compare Calibration** tool, and review tune revisions cleanly on GitHub.

Tested on **2004–2008 Acura TSX (K24A2 / CL9)** with **Hondata FlashProManager v4.7.7.0**.

---

## Why This Exists

Hondata `.fpcal` files are binary and cannot be diffed line-by-line in Git. This workflow solves that with two complementary tools:

1. **Automated Lua Plugin (`plugin/fpcal_inspector/main.lua`)** — Dumps every scalar parameter, axis, 1D/2D table, and 3D map (187 tables, 16,777 cells on the 2004–2008 TSX) into a deterministic `.full_export.txt` file (~1,586 lines / ~125 KB) with no timestamps or absolute paths, so repeated exports of the same tune are byte-identical.
2. **Native Compare Calibration** — FlashProManager's `File -> Compare Calibration` gives a quick high-level summary of modified scalars and table cell-diff counts for fast sanity checks.

---

## Repository Setup (Git)

Add a `.gitattributes` file so Git treats `.fpcal` files as binary and normalizes export line endings for clean diffs:

```gitattributes
*.fpcal binary
*.full_export.txt text eol=lf
```

---

## Quick Start

1. **Create the output directory**
   Ensure `C:\temp\` exists (the plugin cannot create folders automatically; you can change `OUT_DIR` at the top of `plugin/fpcal_inspector/main.lua`).

2. **Install the plugin**
   In FlashProManager, go to `Plugins -> Manage Plugins` and note the plugins path near the bottom of the dialog (typically `C:\Users\<USER>\AppData\Local\Hondata\FlashPro\Plugins\`).
   Create a subfolder named `fpcal_inspector` and place `main.lua`, `info.xml`, and `desc.rtf` from `plugin/fpcal_inspector/` inside it.

3. **Reload & verify**
   In `Plugins -> Manage Plugins`, select **FPCal Inspector** and click **Reload** (if an edited `main.lua` behaves like the previous version, fully exit and restart FlashProManager). Confirm zero initialization errors in **Plugin Output**.

4. **Export a calibration**
   Close all modal plugin dialogs (**Plugin Output** and **Manage Plugins**), open your `.fpcal` file via `File -> Open Calibration`, and run **FPCal Inspector** from the **Plugin** menu.
   Verify the final line of `C:\temp\<calibration>.full_export.txt` reads:
   ```text
   === EXPORT COMPLETE | tables=187 | cells=16777 | errors=0 | warnings=0 ===
   ```

5. **Run FlashPro's native Compare check**
   With your baseline (`factory.fpcal`) open, run `File -> Compare Calibration` against your revised tune (`tuned.fpcal`) and note scalar changes and modified cell counts.

6. **Diff & commit**
   ```bash
   git diff --no-index factory.full_export.txt tuned.full_export.txt
   ```
   Or use `tools/fpdiff.py` for axis-aware cell diffs and multi-revision drift tracking:
   ```bash
   python3 tools/fpdiff.py base.txt tuned.txt --cells 3
   ```

---

## Known Quirks & Workarounds (FlashProManager 4.7.7.0)

| Issue | Cause / Detail | Fix / Workaround |
| --- | --- | --- |
| `OnCalibrationOpen` blocked / `cal is nil` | **Plugin Output** and **Manage Plugins** are blocking modal dialogs and suppress lifecycle hooks. | Close both dialogs completely; invoke **FPCal Inspector** manually from the **Plugin** menu. |
| Inflated 119,000-line exports (5.87 MB) | `value()` silently ignores extra indexes, so probing every table with 3 indexes wrote 1D/2D/axis tables as phantom 64×16 grids. | Use exact index counts per table kind (fixed in v2; ~1,586 lines / ~125 KB). |
| Missing Lua API methods | `os.getenv`, `dimensions()`, and `GetValue()` are `nil` in this build. | Use `io.open`, `os.date`, `kind()`, `length()`, `index()`, and `value()`. |
| `length()` on 3D tables | Returns the cell count of **one layer** (e.g., `400` for a 20×20×5 map), not the full table. | Compute total expected cells as `len * d3`. |
| Compare cell-count confusion | Lines like `Ignition high | 910 | differences` show modified **cell counts**, not degrees or % fuel. | Read scalar rows as values and table rows as cell counts. |
| Old script still runs after edit | FlashProManager caches loaded Lua chunks. | Fully exit and restart FlashProManager if **Reload** doesn't pick up changes. |

---

## Reference Table Structure (04–08 TSX / K24A2)

- **Tables `[001]`–`[058]`**: Scalar parameters (`kind=0`)
- **Tables `[059]`–`[121]`**: Axis/index tables (`kind=1`), starting with `[059] Rpm index low`
- **Tables `[122]`–`[127]`**: Six 3D maps (`kind=4`)
- **Remaining tables**: 1D (`kind=2`) and 2D (`kind=3`) lookup tables

Every table header includes a rolling hash so changed tables can be identified by diffing header lines alone.

---

## AI Agent Review Guidelines

When feeding exports to an LLM or automated reviewer:

- **Prefer diffs over full dumps**: Send `git diff --no-index` patches, `fpdiff.py` output, FlashPro Compare summaries, or 20–40 targeted tables.
- **Check truncation**: Confirm the tail reaches index `[187]` and the `EXPORT COMPLETE` line reports `errors=0 | warnings=0`.
- **GUI change markers**: No dot = factory default; **yellow dot** = changed in a prior saved session; **red dot** = uncommitted change in the current session.
- **Safety checks**: Verify knock tables (`K.Control`, knock retard, knock sensitivity) before approving timing advances, flag aggressive rev-limiter hysteresis (<200 RPM between cut and recover), and check VTEC crossover coherence between low-cam and high-cam ignition/VTC maps.
