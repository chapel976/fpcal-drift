-- FPCal Inspector: full, diff-ready calibration export for Hondata FlashProManager 4.7.7.0
--
-- Run from Plugin -> FPCal Inspector with a calibration open.
-- Output: C:\temp\<calibration name>.full_export.txt (path is editable in the prompt).
--
-- Facts about this build that the script relies on (all observed, see the workflow doc):
--   * Table methods that exist: name kind type unit valuename readonly size length index value setvalue
--   * dimensions() and GetValue() are documented by Hondata but are nil in this build. Do not use them.
--   * os.getenv is nil. io.open and os.date work.
--   * value() needs EXACTLY the right number of indexes for the table kind:
--       kind 0 parameter, 1 axis/index, 2 1D table : value(i)
--       kind 3 2D table                            : value(a, b)
--       kind 4 3D table                            : value(a, b, c)   (a=load col, b=rpm row, c=cam layer)
--     length() is the cell count of one layer for kind 4 (400 for the 20x20x5 maps).
--     Out-of-range indexes raise an error, but EXTRA indexes are silently ignored.
--     That is why probing with more indexes than the table has produced phantom rows and slices.
--   * The loader needs a global function main() AND a returned table that contains it.

require("utilities")
pcall(require, "constants")

-- Default output folder. The plugin cannot create folders, so C:\temp must already exist.
local OUT_DIR = "C:\\temp\\"

-- Set to true to add an export time to the header. Leave false so two exports of the same tune are byte-identical.
local INCLUDE_TIMESTAMP = false

local unpack_args = table.unpack or unpack

local KIND_NAME = { [0] = "parameter", [1] = "index", [2] = "table1d", [3] = "table2d", [4] = "table3d" }
local KIND_ARGS = { [0] = 1, [1] = 1, [2] = 1, [3] = 2, [4] = 3 }

local function safe_call(fn, ...)
    local ok, res = pcall(fn, ...)
    if ok then return true, res end
    return false, tostring(res)
end

local function safe_lookup(tbl, key, fallback)
    if type(tbl) == "table" and tbl[key] ~= nil then
        return tostring(tbl[key])
    end
    return tostring(fallback)
end

-- Deterministic number text: same value always gives the same string.
local function fmt_num(v)
    if v == nil then return "nil" end
    if type(v) ~= "number" then return tostring(v) end
    if v ~= v then return "nan" end
    if v == math.huge then return "inf" end
    if v == -math.huge then return "-inf" end
    local s = string.format("%.6f", v)
    s = s:gsub("0+$", "")
    s = s:gsub("%.$", "")
    if s == "-0" or s == "" then s = "0" end
    return s
end

-- Small rolling hash so each table header carries a fingerprint of its data.
-- Changed tables can then be found by diffing the header lines alone.
local function hash_update(h, s)
    for i = 1, #s do
        h = (h * 31 + s:byte(i)) % 4294967296
    end
    return h
end

local function write_line(f, s)
    f:write(s .. "\n")
end

-- Number of valid consecutive indexes along one axis. Only call with the exact index count for the table.
local function probe_axis(read_fn, limit)
    local count = 0
    for i = 1, limit do
        local ok, v = pcall(read_fn, i)
        if not ok or type(v) ~= "number" then break end
        count = i
    end
    return count
end

local function out_path_for(cal_path)
    local n = tostring(cal_path or "calibration"):match("([^\\/]+)$") or "calibration"
    n = n:gsub("%.[Ff][Pp][Cc][Aa][Ll]$", "")
    return OUT_DIR .. n .. ".full_export.txt"
end

local function base_name(cal_path)
    local n = tostring(cal_path or "unknown"):match("([^\\/]+)$") or "unknown"
    return n
end

-- Reads one table. Returns: lines (array), cells, errors, warnings, hash
local function read_table(t, len, kind)
    local lines, errors, warnings, cells = {}, 0, 0, 0
    local expected = len
    local h = 5381

    local function add(s)
        lines[#lines + 1] = s
        h = hash_update(h, s)
    end

    local function cell(...)
        local args = { ... }
        local ok, v = pcall(function() return t:value(unpack_args(args)) end)
        if not ok then
            errors = errors + 1
            return "ERR:" .. tostring(v)
        end
        cells = cells + 1
        return fmt_num(v)
    end

    if len == 0 then
        add("  value: <empty>")
        return lines, cells, errors, warnings, h
    end

    local nargs = KIND_ARGS[kind]
    if nargs == nil then
        -- Unknown kind: do not guess a shape. Fall back to a flat 1D read and flag it.
        warnings = warnings + 1
        add("  WARN: unknown kind " .. tostring(kind) .. ", read as flat 1D")
        nargs = 1
    end

    -- Axis tables: t:index(n) returns the axis Table for argument n (observed in 4.7.7.0).
    -- 1D tables use index(1); 2D use 1..2; 3D use 1..3. Anything that is not a kind=1 table is ignored.
    local naxes = (kind == 2 and 1) or (kind == 3 and 2) or (kind == 4 and 3) or 0
    local axis_len = {}
    if naxes > 0 and len > 1 then
        local parts = {}
        for i = 1, naxes do
            local nm, al = "?", 0
            local ok, a = pcall(function() return t:index(i) end)
            if ok and a ~= nil then
                local okk, ak = pcall(function() return a:kind() end)
                local okn, an = pcall(function() return a:name() end)
                local okl, alen = pcall(function() return a:length() end)
                if okk and ak == 1 and okn and okl then nm, al = tostring(an), alen end
            end
            axis_len[i] = al
            parts[#parts + 1] = string.format("arg%d=%s(%d)", i, nm, al)
        end
        add("  axes: " .. table.concat(parts, "; "))
    end
    local function check_axes(dims)
        for i = 1, #axis_len do
            if axis_len[i] > 0 and axis_len[i] ~= dims[i] then
                warnings = warnings + 1
                add(string.format("  WARN: axis arg%d has %d points but table has %d", i, axis_len[i], dims[i] or 0))
            end
        end
    end

    if nargs == 1 then
        if len == 1 then
            add("  value: " .. cell(1))
        else
            local vals = {}
            for i = 1, len do vals[#vals + 1] = cell(i) end
            add(string.format("  shape=1d(%d)", len))
            check_axes({ len })
            add("  vals: " .. table.concat(vals, ", "))
        end
    elseif nargs == 2 then
        local d1 = probe_axis(function(a) return t:value(a, 1) end, len)
        local d2 = probe_axis(function(b) return t:value(1, b) end, len)
        add(string.format("  shape=2d(%dx%d) [arg1=col, arg2=row]", d1, d2))
        check_axes({ d1, d2 })
        if d1 * d2 ~= len then
            warnings = warnings + 1
            add(string.format("  WARN: shape %dx%d=%d does not match length %d", d1, d2, d1 * d2, len))
        end
        for r = 1, d2 do
            local row = {}
            for c = 1, d1 do row[#row + 1] = cell(c, r) end
            add(string.format("  r%02d: %s", r, table.concat(row, ", ")))
        end
    else
        local d1 = probe_axis(function(a) return t:value(a, 1, 1) end, len)
        local d2 = probe_axis(function(b) return t:value(1, b, 1) end, len)
        local d3 = probe_axis(function(c) return t:value(1, 1, c) end, len)
        add(string.format("  shape=3d(%dx%dx%d) [arg1=load_col, arg2=rpm_row, arg3=cam_idx]", d1, d2, d3))
        check_axes({ d1, d2, d3 })
        -- For 3D tables length() is the size of ONE layer (observed: 400 for a 20x20x5 table).
        if d1 * d2 ~= len then
            warnings = warnings + 1
            add(string.format("  WARN: layer shape %dx%d=%d does not match length %d", d1, d2, d1 * d2, len))
        end
        expected = len * d3
        for k = 1, d3 do
            add(string.format("  -- slice k=%d", k))
            for r = 1, d2 do
                local row = {}
                for c = 1, d1 do row[#row + 1] = cell(c, r, k) end
                add(string.format("    r%02d: %s", r, table.concat(row, ", ")))
            end
        end
    end

    -- Integrity check: cells read must equal the table's own length.
    if errors == 0 and cells ~= expected then
        warnings = warnings + 1
        add(string.format("  WARN: read %d cells but expected %d", cells, expected))
    end

    return lines, cells, errors, warnings, h
end

function main()
    local cal = Calibration
    if not cal then
        ShowMessage("Calibration object is nil.")
        return
    end

    local ok_loaded, loaded = safe_call(function() return cal:loaded() end)
    if ok_loaded and not loaded then
        ShowMessage("No calibration loaded. Open a .fpcal file first.")
        return
    end

    local ok_fn, fname = safe_call(function() return cal:filename() end)
    local ok_cnt, count = safe_call(function() return cal:tablecount() end)
    if not ok_cnt or type(count) ~= "number" then
        ShowMessage("Could not read tablecount().")
        return
    end

    if count == 0 then
        ShowMessage("This calibration exposes 0 tables to scripts, so nothing was exported. Reopen the calibration and try again.")
        return
    end

    local out_path = InputQuery(
        "Export Full Calibration (Diff-Ready)",
        "Output file path:",
        out_path_for(ok_fn and fname or "calibration")
    )
    if not out_path or out_path == "" then return end

    local f, err = io.open(out_path, "w")
    if not f then
        ShowMessage("Failed to open output file: " .. tostring(err) .. "\n\nIf the folder does not exist (default C:\\temp), create it and run again.")
        return
    end

    local total_errors, total_warnings, total_cells = 0, 0, 0

    write_line(f, "=== FLASHPRO FULL CALIBRATION EXPORT (DIFF-READY) v2 ===")
    write_line(f, "file: " .. (ok_fn and base_name(fname) or ("ERR:" .. tostring(fname))))
    write_line(f, "tables: " .. tostring(count))
    if INCLUDE_TIMESTAMP then
        local ts = (os and os.date) and os.date("%Y-%m-%d %H:%M:%S") or "n/a"
        write_line(f, "exported: " .. ts)
    end
    write_line(f, "")

    for i = 1, count do
        local body_ok, body_err = pcall(function()
            local ok_t, t = safe_call(function() return cal:table(i) end)
            if not ok_t or not t then
                total_errors = total_errors + 1
                write_line(f, string.format("[%03d] ERROR reading table: %s", i, tostring(t)))
                write_line(f, "")
                return
            end

            local _, name   = safe_call(function() return t:name() end)
            local _, len    = safe_call(function() return t:length() end)
            local _, size   = safe_call(function() return t:size() end)
            local ok_k, kind = safe_call(function() return t:kind() end)
            local ok_ro, ro = safe_call(function() return t:readonly() end)
            local ok_u, uid = safe_call(function() return t:unit() end)
            local ok_ty, tid = safe_call(function() return t:type() end)
            local ok_vn, vn = safe_call(function() return t:valuename() end)

            len  = (type(len) == "number") and len or 0
            size = (type(size) == "number") and size or 0
            kind = (ok_k and type(kind) == "number") and kind or -1

            local ro_str   = (ok_ro and ro) and "true" or "false"
            local unit_str = (ok_vn and vn) and tostring(vn) or safe_lookup(Hondata and Hondata.UnitUnit, uid, ok_u and uid or "?")
            local type_str = safe_lookup(Hondata and Hondata.TypeName, tid, ok_ty and tid or "?")

            local lines, cells, errs, warns, h = read_table(t, len, kind)
            total_errors = total_errors + errs
            total_warnings = total_warnings + warns
            total_cells = total_cells + cells

            write_line(f, string.format(
                "[%03d] %s | kind=%d(%s) len=%d size=%d readonly=%s type=%s unit=%s | cells=%d hash=%08x",
                i, tostring(name), kind, KIND_NAME[kind] or "unknown", len, size, ro_str, type_str, unit_str, cells, h
            ))
            for _, line in ipairs(lines) do write_line(f, line) end
            write_line(f, "")
        end)
        if not body_ok then
            total_errors = total_errors + 1
            write_line(f, string.format("[%03d] ERROR exporting table: %s", i, tostring(body_err)))
            write_line(f, "")
        end
        f:flush()
    end

    write_line(f, string.format("=== EXPORT COMPLETE | tables=%d | cells=%d | errors=%d | warnings=%d ===",
        count, total_cells, total_errors, total_warnings))
    f:close()
    ShowMessage(string.format("Done. %d tables, %d cells, errors: %d, warnings: %d\n%s",
        count, total_cells, total_errors, total_warnings, out_path))
end

return {
    main = main
}
