# FlashProManager 4.7.7.0 Lua API findings (observed)

- Loader needs a global `function main()` and a returned table containing it. Plugins run from the Plugin menu. OnCalibrationOpen did not fire usefully. Plugin Output and Manage Plugins windows are modal.
- `os.getenv` is nil. `io.open` and `os.date` work.
- Table methods: name kind type unit valuename readonly size length index value setvalue. `dimensions()` and `GetValue()` are documented but nil in this build.
- Kinds: 0 parameter, 1 axis, 2 1D, 3 2D, 4 3D. `value()` takes 1, 1, 1, 2, 3 indexes. Out-of-range throws; extra indexes are ignored.
- Kind 4 `length()` is the cell count of ONE layer (400 for a 20x20x5 map). 3D index order: (load col, rpm row, cam layer).
- `t:index(n)` returns the axis Table (kind 1) for argument n. For kind 3 a higher n can return a kind 0 scalar, ignore anything that is not kind 1. `index()` and `index(0)` error. Kind 0 and 1 return nil.
- Real structure (TSX K24A2): 187 tables numbered 1 to 187. 1-58 scalars, 59-121 axes, 122-127 the six 3D maps (Ignition/Fuel/Knock ignition limit, low/high), the rest 1D and 2D.
- Export size: about 1,520 lines, 16,777 cells, about 125 KB. Deterministic: no timestamp, per-table cell count and rolling hash.
- Mock tests (lupa) are not the real FlashPro. Verify on the real app.
