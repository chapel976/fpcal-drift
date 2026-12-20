# fpcal-drift

Track how Hondata FlashPro calibration variables change from one tune to the next.
`.fpcal` files are opaque binary, so a Lua plugin exports every table to text and
`tools/fpdiff.py` diffs and drift-checks the exports. Built for a 2008 Acura TSX 6MT (K24A2),
FlashProManager 4.7.7.0.

## Layout
- `plugin/fpcal_inspector/` FlashPro plugin (`main.lua`, `info.xml`, `desc.rtf`). Read-only.
- `tools/fpdiff.py` diff and drift tool (Python 3, standard library only).
- `exports/` one `<name>.full_export.txt` per tune (about 1,500 lines, 125 KB each).
- `reports/` saved diff and drift reports.
- `tests/` acceptance test: the diff must reproduce FlashPro's Compare Calibration counts.
- `TUNES.md` tune log: what changed in each tune, and why.
- `.github/workflows/test.yml` runs the tests on every push.
- `docs/api-findings.md` what this FlashPro build's Lua API does and does not do.

## Export a tune
1. FlashPro: Options > Settings > General > enable "Enable scripting and plugins".
2. Copy `plugin/fpcal_inspector` to `C:\Users\<you>\AppData\Local\Hondata\FlashPro\Plugins\`.
3. Create `C:\temp`. Restart FlashPro after changing `main.lua`; it caches the old version.
4. Open a calibration, then Plugin > FPCal Inspector. Output: `C:\temp\<name>.full_export.txt`.
5. Last line must read `EXPORT COMPLETE | tables=187 | ... | errors=0 | warnings=0`.
   Copy the file into `exports/`.

## Compare tunes
    python3 tools/fpdiff.py exports/factory.full_export.txt exports/tuned.full_export.txt --cells 3
    python3 tools/fpdiff.py exports/factory.full_export.txt exports/tuned.full_export.txt exports/45tune.full_export.txt --out reports/drift.txt

Three or more files add a drift matrix against the first file. Cells are labeled with their
axis values (load, rpm, cam). When an axis table moved, the report says `AXIS SHIFTED` and adds
a PHYSICAL compare (base resampled onto the new axes); read that line, not the raw cell count.

## Test
    python3 -m unittest discover -s tests -v

`tests/compare_counts.json` holds counts read from FlashPro's Compare window. Compare names the
VTEC rpm window index table "VTEC window pressure Load Index" and does not list the cam angle
index tables, so those are listed as known extras.

## Workflow per iteration
1. Export the new tune into `exports/`.
2. Write the diff against the previous tune to `reports/`.
3. Add the Compare counts to `tests/compare_counts.json` and run the tests.
4. Add an entry to `TUNES.md`.
5. Commit the export, report, test data and log entry together. Put the Compare counts in the message.

## Notes
- Exports are deterministic (no timestamp), so re-exporting the same tune is byte-identical.
- `exports/factory.full_export.txt` comes from Hondata's stock calibration. Keep this repo private.
- Mock tests of the plugin used a stand-in for the FlashPro API, not the real application.
