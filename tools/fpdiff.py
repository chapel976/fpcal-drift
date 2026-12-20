#!/usr/bin/env python3
"""fpdiff: compare FlashPro full_export.txt files (made by the fpcal_inspector main.lua v2).

  python3 fpdiff.py base.txt tuned.txt              two-file diff
  python3 fpdiff.py base.txt rev1.txt rev2.txt ...  drift report across iterations
  options: --cells N   list up to N changed cells per table (default 0 = summary only)
           --all       include unchanged tables in the summary
           --out FILE  also write the report to FILE (UTF-8)
Tables are matched by name, not index. Stdlib only.
"""
import re, sys, argparse, bisect, itertools

HDR = re.compile(r'^\[(\d+)\] (.*?) \| kind=(-?\d+)(?:\((\w+)\))? len=(\d+) size=(\d+) .*?(?:\| cells=(\d+) hash=([0-9a-f]+))?$')
KNAME = {0: 'parameter', 1: 'index', 2: 'table1d', 3: 'table2d', 4: 'table3d'}

def dims_of(shape):
    m = re.match(r'\w+\(([\dx]+)\)', shape or '')
    return tuple(int(x) for x in m.group(1).split('x')) if m else ()

def finalize(t):
    """Turn raw rows into cells. Old (pre-v2) exports carry phantom rows/slices that are exact
    copies; they are dropped here using the table kind, after checking they really are copies."""
    kind, ln, rows, dims = t['kind'], t['len'], t['rows'], dims_of(t['shape'])
    c = t['cells']
    if t['val'] is not None:
        c[(1,)] = t['val']
    elif kind in (0, 1, 2) or not dims or (kind not in KNAME):
        vals = rows.get((1, 1), [])
        if len(vals) < ln: t['warn'].append(f"only {len(vals)} of {ln} values")
        for i, v in enumerate(vals[:ln], 1): c[(i,)] = v
        if t['legacy'] and any(rows[k] != vals for k in rows if k[0] == 1):
            t['warn'].append("phantom rows are not identical copies")
    elif kind == 3:
        d1 = dims[0]; nrows = ln // d1 if d1 else 0
        if d1 * nrows != ln: t['warn'].append(f"shape {dims} vs len {ln}")
        for r in range(1, nrows + 1):
            for ci, v in enumerate(rows.get((1, r), []), 1): c[(ci, r)] = v
        if t['legacy']:
            for (k, r), v in rows.items():
                if k > 1 and v != rows.get((1, r)): t['warn'].append("phantom slices are not identical copies"); break
    else:  # kind 4: real 3D, all slices and rows as exported
        for (k, r), vals in rows.items():
            for ci, v in enumerate(vals, 1): c[(ci, r, k)] = v
        if dims and dims[0] * dims[1] != ln: t['warn'].append(f"shape {dims} vs per-layer len {ln}")

def parse(path):
    tables, order, cur, k, trailer, legacy = {}, [], None, 1, None, 0
    def close():
        if cur is not None: finalize(cur)
    with open(path, encoding='utf-8', errors='replace') as fh:
        lines = fh.readlines()
    for raw in lines:
        l = raw.rstrip('\n')
        m = HDR.match(l)
        if m:
            close()
            idx, name, kind, kname, ln, size, cells, h = m.groups()
            key = name if name not in tables else f"{name}#{idx}"
            cur = dict(idx=int(idx), name=name, kind=int(kind), kname=kname or KNAME.get(int(kind), '?'),
                       len=int(ln), cells={}, rows={}, val=None, shape=None, hash=h, warn=[],
                       legacy=(h is None), axes=[])
            legacy += cur['legacy']
            tables[key] = cur; order.append(key); k = 1
            continue
        if l.startswith('=== EXPORT COMPLETE'):
            trailer = l; continue
        if cur is None: continue
        s = l.strip()
        if s.startswith('shape='):
            cur['shape'] = s.split()[0][6:]
        elif s.startswith('WARN') or 'ERR:' in s:
            cur['warn'].append(s)
        elif s.startswith('axes:'):
            for part in s[5:].split(';'):
                mm = re.match(r'\s*arg(\d+)=(.*)\((\d+)\)\s*$', part)
                if mm: cur['axes'].append((int(mm.group(1)), mm.group(2), int(mm.group(3))))
        elif s.startswith('value:'):
            cur['val'] = s[6:].strip()
        elif s.startswith('vals:'):
            cur['rows'][(1, 1)] = s[5:].strip().split(', ')
        elif s.startswith('-- slice k='):
            k = int(s.split('=')[1])
        else:
            m2 = re.match(r'r(\d+): (.*)', s)
            if m2: cur['rows'][(k, int(m2.group(1)))] = m2.group(2).split(', ')
    close()
    return tables, order, trailer, legacy

def axis_label(tabs, t, co):
    """Describe a cell coordinate with axis values, e.g. 'Rpm index low[7]=3000, Load index expanded[3]=0.45'."""
    out = []
    for n, name, _ in t['axes']:
        if n - 1 >= len(co) or name == '?': continue
        i = co[n - 1]
        ax = tabs.get(name)
        v = ax['cells'].get((i,)) if ax else None
        out.append(f"{name}[{i}]={v if v is not None else '?'}")
    return ', '.join(out) if out else str(co)

def shifted_axes(ta, tb, t):
    """Axis tables used by t whose values differ between the two exports."""
    res = []
    for n, name, _ in t['axes']:
        a, b = ta.get(name), tb.get(name)
        if a and b and a['cells'] != b['cells']: res.append(name)
    return res

def axis_vals(tabs, t):
    """Numeric axis values per dimension for table t, or None if any axis is unknown/non-numeric/not ascending."""
    out = []
    for n, name, ln in sorted(t['axes']):
        ax = tabs.get(name)
        if not ax or name == '?': return None
        v = [num(ax['cells'].get((i,))) for i in range(1, ln + 1)]
        if any(x is None for x in v) or any(v[i] > v[i + 1] for i in range(len(v) - 1)): return None
        out.append(v)
    return out if out else None

def interp(t, axes, pt):
    """Multilinear interpolation of table t (cells keyed by 1-based coords) at physical point pt, clamped to the axis range."""
    corners = []
    for v, x in zip(axes, pt):
        x = min(max(x, v[0]), v[-1])
        j = max(1, min(bisect.bisect_right(v, x), len(v) - 1)) - 1 if len(v) > 1 else 0
        if len(v) == 1: corners.append([(j + 1, 1.0)]); continue
        span = v[j + 1] - v[j]
        f = 0.0 if span == 0 else (x - v[j]) / span
        corners.append([(j + 1, 1 - f), (j + 2, f)])
    tot = 0.0
    for combo in itertools.product(*corners):
        w = 1.0
        for _, wi in combo: w *= wi
        if w == 0: continue
        c = num(t['cells'].get(tuple(i for i, _ in combo)))
        if c is None: return None
        tot += w * c
    return tot

def physical_compare(ta, tb, k, show):
    """Resample base table onto tuned axes: what base would output at each tuned breakpoint vs what tuned outputs."""
    a, b = ta[k], tb[k]
    aa, ab = axis_vals(ta, a), axis_vals(tb, b)
    if not aa or not ab or len(aa) != len(ab): print(f"        (physical compare skipped: axes not numeric/ascending)"); return
    ch = []
    for co in sorted(b['cells'], key=lambda t: t[::-1]):
        vb = num(b['cells'][co])
        if vb is None: continue
        pt = [ab[d][co[d] - 1] for d in range(len(co))]
        va = interp(a, aa, pt)
        if va is None: continue
        if abs(va - vb) > 1e-6 * max(1.0, abs(vb)): ch.append((co, va, vb))
    tot = len(b['cells'])
    d = [vb - va for _, va, vb in ch]
    mx = max(d, key=abs) if d else 0; mean = sum(d) / len(d) if d else 0
    print(f"        PHYSICAL (base resampled onto tuned axes): {len(ch)}/{tot} points differ, max {mx:+.6g}, mean {mean:+.6g}")
    for co, va, vb in ch[:show]:
        print(f"          {axis_label(tb, b, co)}: base-equivalent {va:.6g} -> {vb:.6g}")

def num(x):
    try: return float(x)
    except ValueError: return None

def diff_table(a, b):
    ch = []
    for co in sorted(set(a['cells']) | set(b['cells']), key=lambda t: t[::-1]):
        va, vb = a['cells'].get(co), b['cells'].get(co)
        if va != vb:
            ch.append((co, va, vb))
    return ch

def stats(ch):
    d = [num(vb) - num(va) for _, va, vb in ch if num(va) is not None and num(vb) is not None]
    if not d: return '', ''
    return f"{max(d, key=abs):+.6g}", f"{sum(d)/len(d):+.6g}"

def check(path, tr):
    t, o, trailer, legacy = tr
    if not trailer: print(f"WARNING: {path}: no EXPORT COMPLETE line, file may be truncated")
    elif 'errors=0' not in trailer or ('warnings=' in trailer and 'warnings=0' not in trailer):
        print(f"WARNING: {path}: {trailer}")
    if legacy:
        print(f"NOTE: {path}: pre-v2 export, phantom rows/slices in {legacy} tables were dropped (checked to be identical copies)")
    for k in o:
        for w in t[k]['warn']: print(f"WARNING: {path}: [{t[k]['idx']:03d}] {k}: {w}")

def pair_report(pa, pb, na, nb, show_cells, show_all):
    ta, oa = pa[0], pa[1]; tb, ob = pb[0], pb[1]
    print(f"\n=== {na}  ->  {nb} ===")
    added = [k for k in ob if k not in ta]; removed = [k for k in oa if k not in tb]
    for k in added: print(f"  ADDED table: {k}")
    for k in removed: print(f"  REMOVED table: {k}")
    scal, rows, axis = [], [], []
    for k in ob:
        if k not in ta: continue
        a, b = ta[k], tb[k]
        if a['shape'] != b['shape'] or a['kind'] != b['kind']:
            print(f"  SHAPE CHANGE {k}: {a['kind']}/{a['shape']} -> {b['kind']}/{b['shape']}")
        if a['hash'] == b['hash'] and a['cells'] == b['cells']:
            continue
        ch = diff_table(a, b)
        if not ch: continue
        if b['kind'] == 0:
            scal.append((k, ch[0][1], ch[0][2]))
        else:
            rows.append((k, b['kname'], len(ch), len(b['cells']), *stats(ch), ch))
            if b['kind'] == 1: axis.append(k)
    print(f"  tables changed: {len(scal) + len(rows)}  (scalars {len(scal)}, tables {len(rows)})")
    if scal:
        print("\n  Scalar changes")
        w = max(len(s[0]) for s in scal)
        for k, va, vb in scal: print(f"    {k:<{w}}  {va} -> {vb}")
    if rows:
        print("\n  Table changes (cells changed / total, max delta, mean delta)")
        w = max(len(r[0]) for r in rows)
        for k, kn, n, tot, mx, mean, ch in rows:
            print(f"    {k:<{w}}  {kn:<8} {n:>5}/{tot:<5}  max {mx:>10}  mean {mean:>10}")
            sh = shifted_axes(ta, tb, tb[k]) if k in tb else []
            if sh and k not in axis:
                print(f"        AXIS SHIFTED: {', '.join(sh)} (same cell = different physical point)")
                physical_compare(ta, tb, k, show_cells)
            for co, va, vb in ch[:show_cells]:
                if tb[k]['axes'] and len(co) > 1 or (tb[k]['axes'] and tb[k]['kind'] == 2):
                    la, lb = axis_label(ta, ta[k], co), axis_label(tb, tb[k], co)
                    print(f"        {lb}: {va} -> {vb}" + (f"   (base axes: {la})" if la != lb else ''))
                else:
                    print(f"        {co}: {va} -> {vb}")
    if axis:
        print(f"\n  NOTE: axis tables changed ({', '.join(axis)}). Cell coordinates in tables that use them may")
        print("        now map to different RPM/load/cam values, so compare those tables with care.")
    return {r[0]: r[2] for r in rows} | {s[0]: 1 for s in scal}

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+'); ap.add_argument('--cells', type=int, default=0)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    if len(a.files) < 2: ap.error('need at least two export files')
    if a.out:
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run(a)
        text = buf.getvalue()
        sys.stdout.write(text)
        open(a.out, 'w', encoding='utf-8', newline='\n').write(text)
    else:
        run(a)

def run(a):
    P = [parse(f) for f in a.files]
    for f, p in zip(a.files, P): check(f, p)
    names = [re.sub(r'\.full_export\.txt$', '', f.replace('\\', '/').split('/')[-1]) for f in a.files]
    base_changes = []
    for i in range(1, len(P)):
        pair_report(P[i-1], P[i], names[i-1], names[i], a.cells, a.all)
        if i == 1 and len(P) == 2: pass
    if len(P) > 2:
        print("\n=== Drift vs baseline (cells changed relative to " + names[0] + ") ===")
        keys = sorted({k for t, o, *_ in P[1:] for k in o if k in P[0][0]})
        w = max(len(k) for k in keys) if keys else 10
        print("  " + " " * w + "  " + "  ".join(f"{n[:12]:>12}" for n in names[1:]))
        for k in keys:
            vals = []
            for p in P[1:]:
                vals.append(len(diff_table(P[0][0][k], p[0][k])) if k in p[0] else -1)
            if any(vals) or a.all:
                print("  " + f"{k:<{w}}" + "  " + "  ".join(f"{v:>12}" for v in vals))

if __name__ == '__main__':
    main()
