"""Dependency-free SVG charts (render natively on GitHub)."""
import math

PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000", "#999999"]


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _nice(lo, hi, n=5):
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            step = m * mag
            break
    a = math.floor(lo / step) * step
    b = math.ceil(hi / step) * step
    ticks, v = [], a
    while v <= b + step * 0.01:
        ticks.append(round(v, 10))
        v += step
    return a, b, ticks


def _fmt(v):
    if abs(v) >= 1000:
        return f"{v/1000:g}k"
    return f"{v:.3g}"


def line_chart(series, path, title="", xlabel="time (s)", ylabel="", dx=1.0, markers=(), logy=False,
               w=760, h=340, ymax=None):
    L, R, T, B = 64, 200, 36, 46
    w = max(w, 820)
    pw, ph = w - L - R, h - T - B
    clean = {}
    for k, ys in series.items():
        c = [(i * dx, y) for i, y in enumerate(ys) if y == y and abs(y) != float("inf")]
        if logy:
            c = [(x, y) for x, y in c if y > 0]
        if c:
            clean[k] = c
    if not clean:
        open(path, "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="60"><text x="10" y="30" font-family="sans-serif">{_esc(title)}: no data</text></svg>')
        return
    xs = [x for c in clean.values() for x, _ in c]
    ys_all = [y for c in clean.values() for _, y in c]
    x0, x1 = min(xs), max(xs) or 1
    if logy:
        lo, hi = math.floor(math.log10(min(ys_all))), math.ceil(math.log10(max(ys_all)))
        hi = max(hi, lo + 1)
        ty = list(range(lo, hi + 1))
        f = lambda y: T + ph - (math.log10(y) - lo) / (hi - lo) * ph
        tlabels = [(f(10 ** t), _fmt(10 ** t)) for t in ty]
    else:
        top = ymax if ymax is not None else max(ys_all)
        a, b, ticks = _nice(min(0, min(ys_all)), top)
        f = lambda y: T + ph - (min(y, b) - a) / (b - a) * ph
        tlabels = [(f(t), _fmt(t)) for t in ticks]
    fx = lambda x: L + (x - x0) / ((x1 - x0) or 1) * pw
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Helvetica,Arial,sans-serif" font-size="11">',
         f'<rect width="{w}" height="{h}" fill="#fff"/>',
         f'<text x="{L}" y="20" font-size="14" font-weight="bold" fill="#222">{_esc(title)}</text>']
    for y, lab in tlabels:
        o.append(f'<line x1="{L}" y1="{y:.1f}" x2="{L+pw}" y2="{y:.1f}" stroke="#e5e5e5"/>')
        o.append(f'<text x="{L-6}" y="{y+4:.1f}" text-anchor="end" fill="#555">{lab}</text>')
    _, _, xt = _nice(x0, x1, 6)
    for t in xt:
        if x0 <= t <= x1:
            o.append(f'<text x="{fx(t):.1f}" y="{T+ph+16}" text-anchor="middle" fill="#555">{_fmt(t)}</text>')
    o.append(f'<line x1="{L}" y1="{T+ph}" x2="{L+pw}" y2="{T+ph}" stroke="#333"/><line x1="{L}" y1="{T}" x2="{L}" y2="{T+ph}" stroke="#333"/>')
    o.append(f'<text x="{L+pw/2}" y="{h-8}" text-anchor="middle" fill="#333">{_esc(xlabel)}</text>')
    o.append(f'<text transform="rotate(-90 14 {T+ph/2})" x="14" y="{T+ph/2}" text-anchor="middle" fill="#333">{_esc(ylabel)}</text>')
    for mi, (t, lab) in enumerate(markers):
        if x0 <= t <= x1:
            o.append(f'<line x1="{fx(t):.1f}" y1="{T}" x2="{fx(t):.1f}" y2="{T+ph}" stroke="#888" stroke-dasharray="4 3"/>')
            o.append(f'<text x="{fx(t)+3:.1f}" y="{T+10+13*(mi%3)}" fill="#555" font-size="10">{_esc(lab)}</text>')
    for i, (k, c) in enumerate(clean.items()):
        col = PALETTE[i % len(PALETTE)]
        pts = " ".join(f"{fx(x):.1f},{f(y):.1f}" for x, y in c)
        dash = ["", ' stroke-dasharray="7 3"', ' stroke-dasharray="2 3"'][i % 3] if i else ""
        o.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.8"{dash} points="{pts}"/>')
        ly = T + 14 + i * 16
        o.append(f'<line x1="{L+pw+12}" y1="{ly}" x2="{L+pw+30}" y2="{ly}" stroke="{col}" stroke-width="2.5"{dash}/>')
        o.append(f'<text x="{L+pw+35}" y="{ly+4}" fill="#333" font-size="10">{_esc(str(k)[:30])}</text>')
    o.append("</svg>")
    open(path, "w").write("\n".join(o))


def bar_chart(labels, values, path, title="", ylabel="", errs=None, w=760, h=320, logy=False):
    L, R, T, B = 64, 20, 36, 70
    pw, ph = w - L - R, h - T - B
    vals = [v if (v == v and abs(v) != float("inf")) else 0 for v in values]
    errs = errs or [0] * len(vals)
    top = max([v + e for v, e in zip(vals, errs)] + [1e-9])
    if logy:
        pos = [v for v in vals if v > 0] or [1]
        lo, hi = math.floor(math.log10(min(pos))), math.ceil(math.log10(max(pos)))
        hi = max(hi, lo + 1)
        f = lambda y: T + ph - (math.log10(max(y, 10 ** lo)) - lo) / (hi - lo) * ph
        tl = [(f(10 ** t), _fmt(10 ** t)) for t in range(lo, hi + 1)]
    else:
        a, b, ticks = _nice(0, top)
        f = lambda y: T + ph - (y - a) / (b - a) * ph
        tl = [(f(t), _fmt(t)) for t in ticks]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Helvetica,Arial,sans-serif" font-size="11">',
         f'<rect width="{w}" height="{h}" fill="#fff"/>',
         f'<text x="{L}" y="20" font-size="14" font-weight="bold" fill="#222">{_esc(title)}</text>']
    for y, lab in tl:
        o.append(f'<line x1="{L}" y1="{y:.1f}" x2="{L+pw}" y2="{y:.1f}" stroke="#e5e5e5"/>')
        o.append(f'<text x="{L-6}" y="{y+4:.1f}" text-anchor="end" fill="#555">{lab}</text>')
    n = len(vals)
    bw = pw / max(1, n)
    for i, (lab, v, e) in enumerate(zip(labels, vals, errs)):
        x = L + i * bw + bw * 0.15
        y = f(v)
        base = f(10 ** lo) if logy else f(0)
        col = PALETTE[i % len(PALETTE)]
        o.append(f'<rect x="{x:.1f}" y="{min(y, base):.1f}" width="{bw*0.7:.1f}" height="{abs(base-y):.1f}" fill="{col}"/>')
        if e and not logy:
            cx = x + bw * 0.35
            o.append(f'<line x1="{cx:.1f}" y1="{f(v+e):.1f}" x2="{cx:.1f}" y2="{f(max(0,v-e)):.1f}" stroke="#222"/>')
        o.append(f'<text x="{x+bw*0.35:.1f}" y="{y-4:.1f}" text-anchor="middle" fill="#222" font-size="10">{_fmt(v)}</text>')
        o.append(f'<text transform="rotate(-25 {x+bw*0.35:.1f} {T+ph+14})" x="{x+bw*0.35:.1f}" y="{T+ph+14}" text-anchor="end" fill="#333">{_esc(str(lab)[:26])}</text>')
    o.append(f'<line x1="{L}" y1="{T+ph}" x2="{L+pw}" y2="{T+ph}" stroke="#333"/>')
    o.append(f'<text transform="rotate(-90 14 {T+ph/2})" x="14" y="{T+ph/2}" text-anchor="middle" fill="#333">{_esc(ylabel)}</text>')
    o.append("</svg>")
    open(path, "w").write("\n".join(o))
