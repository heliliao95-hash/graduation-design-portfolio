import math
import re

FONT = "'Microsoft YaHei','PingFang SC',sans-serif"
INK = "#1f2937"
MUTED = "#6b7280"
GRID = "#e5e7eb"
PALETTE = ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6",
           "#ec4899", "#14b8a6", "#f97316", "#6366f1"]

def _nice_ticks(lo, hi, count=5):
    if hi == lo:
        hi = lo + 1
    raw = (hi - lo) / count
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag
        if (hi - lo) / step <= count:
            break
    start = math.floor(lo / step) * step
    ticks = []
    v = start
    while v <= hi + step * 0.5:
        ticks.append(round(v, 6))
        v += step
    return ticks

def _scale(v, d0, d1, r0, r1):
    if d1 == d0:
        return (r0 + r1) / 2
    return r0 + (v - d0) * (r1 - r0) / (d1 - d0)

def _fmt(v):
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    if abs(v) >= 100:
        return f"{v:.0f}"
    return f"{v:.1f}".rstrip("0").rstrip(".")

def _split_cat(s):
    m = re.match(r"^([^\d]{1,4})(\d.*)$", str(s))
    if m:
        suffix = m.group(2)
        if suffix.endswith("班"):
            suffix = suffix[:-1]
        return [m.group(1), suffix]
    s = str(s)
    if len(s) > 8:
        mid = (len(s) + 1) // 2
        return [s[:mid], s[mid:]]
    return [s]

def _axes(w, h, xr, yr, xlabel, ylabel, xfmt=_fmt, yfmt=_fmt, pad=None,
          xticks=None, xticklabels=True):
    pad = pad or (52, 18, 42, 20)                            
    l, r, b, t = pad
    x0, x1, y0, y1 = l, w - r, h - b, t
    parts = []
    yt = _nice_ticks(yr[0], yr[1])
    for v in yt:
        y = _scale(v, yr[0], yr[1], y0, y1)
        parts.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" '
                     f'stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{x0 - 8}" y="{y + 4:.1f}" text-anchor="end" '
                     f'font-size="11" fill="{MUTED}">{yfmt(v)}</text>')
    xt = _nice_ticks(xr[0], xr[1]) if xticks is None else xticks
    for v in xt:
        x = _scale(v, xr[0], xr[1], x0, x1)
        parts.append(f'<line x1="{x:.1f}" y1="{y0}" x2="{x:.1f}" y2="{y1}" '
                     f'stroke="{GRID}" stroke-width="1" stroke-dasharray="3 4"/>')
        if xticklabels:
            parts.append(f'<text x="{x:.1f}" y="{y0 + 16}" text-anchor="middle" '
                         f'font-size="11" fill="{MUTED}">{xfmt(v)}</text>')
    parts.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="#9ca3af"/>')
    parts.append(f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="#9ca3af"/>')
    if xlabel:
        parts.append(f'<text x="{(x0 + x1) / 2:.0f}" y="{h - 6}" text-anchor="middle" '
                     f'font-size="12" fill="{MUTED}">{xlabel}</text>')
    if ylabel:
        parts.append(f'<text x="14" y="{(y0 + y1) / 2:.0f}" text-anchor="middle" '
                     f'font-size="12" fill="{MUTED}" transform="rotate(-90 14 '
                     f'{(y0 + y1) / 2:.0f})">{ylabel}</text>')
    return "".join(parts), (x0, x1, y0, y1)

def scatter(points, xlabel="", ylabel="", width=620, height=320, color="#2563eb",
            trend=True, highlight=None):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xr = (min(xs) - (max(xs) - min(xs)) * 0.05, max(xs) + (max(xs) - min(xs)) * 0.05)
    yr = (min(ys) - (max(ys) - min(ys)) * 0.06, max(ys) + (max(ys) - min(ys)) * 0.06)
    frame, (x0, x1, y0, y1) = _axes(width, height, xr, yr, xlabel, ylabel)
    body = []
    for px, py in points:
        cx = _scale(px, xr[0], xr[1], x0, x1)
        cy = _scale(py, yr[0], yr[1], y0, y1)
        body.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.1" fill="{color}" '
                    f'fill-opacity="0.55"><title>({_fmt(px)}, {_fmt(py)})</title></circle>')
    if trend and len(points) > 2:
        n = len(points)
        mx, my = sum(xs) / n, sum(ys) / n
        den = sum((x - mx) ** 2 for x in xs)
        if den:
            k = sum((x - mx) * (y - my) for x, y in points) / den
            b = my - k * mx
            p1 = (xr[0], k * xr[0] + b)
            p2 = (xr[1], k * xr[1] + b)
            body.append(
                f'<line x1="{_scale(p1[0], xr[0], xr[1], x0, x1):.1f}" '
                f'y1="{_scale(p1[1], yr[0], yr[1], y0, y1):.1f}" '
                f'x2="{_scale(p2[0], xr[0], xr[1], x0, x1):.1f}" '
                f'y2="{_scale(p2[1], yr[0], yr[1], y0, y1):.1f}" '
                f'stroke="#ef4444" stroke-width="1.6" stroke-dasharray="6 4"/>')
    if highlight:
        for px, py, label in highlight:
            cx = _scale(px, xr[0], xr[1], x0, x1)
            cy = _scale(py, yr[0], yr[1], y0, y1)
            body.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="none" '
                        f'stroke="#f59e0b" stroke-width="2"/>')
            body.append(f'<text x="{cx + 8:.1f}" y="{cy - 8:.1f}" font-size="11" '
                        f'fill="#b45309">{label}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{frame}{"".join(body)}</svg>')

def boxplot(groups, ylabel="成绩", width=620, height=330, color="#2563eb"):
    stats = []
    for name, vals in groups:
        v = sorted(vals)
        n = len(v)

        def q(p):
            if n == 1:
                return v[0]
            pos = (n - 1) * p
            lo = int(math.floor(pos))
            hi = min(lo + 1, n - 1)
            return v[lo] + (v[hi] - v[lo]) * (pos - lo)

        q1, q2, q3 = q(0.25), q(0.5), q(0.75)
        iqr = q3 - q1
        lo = min(x for x in v if x >= q1 - 1.5 * iqr)
        hi = max(x for x in v if x <= q3 + 1.5 * iqr)
        stats.append((name, lo, q1, q2, q3, hi, [x for x in v if x < lo or x > hi], n))
    yr = (min(s[1] for s in stats) - 4, max(s[5] for s in stats) + 4)
    frame, (x0, x1, y0, y1) = _axes(width, height, (0, len(stats)), yr, "", ylabel,
                                    pad=(52, 18, 52, 22),
                                    xticks=[], xticklabels=False)
    body = []
    slot = (x1 - x0) / len(stats)
    for i, (name, lo, q1, q2, q3, hi, out, n) in enumerate(stats):
        cx = x0 + slot * (i + 0.5)
        bw = min(46, slot * 0.44)
        Y = lambda v: _scale(v, yr[0], yr[1], y0, y1)
        body.append(f'<line x1="{cx:.1f}" y1="{Y(hi):.1f}" x2="{cx:.1f}" y2="{Y(q3):.1f}" '
                    f'stroke="{color}" stroke-width="1.4"/>')
        body.append(f'<line x1="{cx:.1f}" y1="{Y(q1):.1f}" x2="{cx:.1f}" y2="{Y(lo):.1f}" '
                    f'stroke="{color}" stroke-width="1.4"/>')
        for yy in (hi, lo):
            body.append(f'<line x1="{cx - bw / 3:.1f}" y1="{Y(yy):.1f}" '
                        f'x2="{cx + bw / 3:.1f}" y2="{Y(yy):.1f}" '
                        f'stroke="{color}" stroke-width="1.4"/>')
        body.append(f'<rect x="{cx - bw / 2:.1f}" y="{Y(q3):.1f}" width="{bw:.1f}" '
                    f'height="{abs(Y(q1) - Y(q3)):.1f}" fill="{color}" fill-opacity="0.22" '
                    f'stroke="{color}" stroke-width="1.4">'
                    f'<title>{name} 中位数 {q2:.1f}，四分位 {q1:.1f}~{q3:.1f}</title></rect>')
        body.append(f'<line x1="{cx - bw / 2:.1f}" y1="{Y(q2):.1f}" '
                    f'x2="{cx + bw / 2:.1f}" y2="{Y(q2):.1f}" '
                    f'stroke="{color}" stroke-width="2.4"/>')
        for o in out[:40]:
            body.append(f'<circle cx="{cx + (hash(str(o)) % 7 - 3) * 1.6:.1f}" '
                        f'y="{Y(o):.1f}" r="2" fill="{color}" fill-opacity="0.45"/>')
        body.append(f'<text x="{cx:.1f}" y="{height - 24}" text-anchor="middle" '
                    f'font-size="11.5" fill="{INK}">{name}</text>')
        body.append(f'<text x="{cx:.1f}" y="{height - 9}" text-anchor="middle" '
                    f'font-size="10.5" fill="{MUTED}">n={n}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{frame}{"".join(body)}</svg>')

def histogram(values, bins=12, xlabel="总评成绩", ylabel="人次", width=620, height=300,
              color="#2563eb", marks=None, xlim=None, xticks=None,
              show_counts=False, bin_labels=False, unit="人次", range_unit="分"):
    if xlim is None:
        lo, hi = min(values), max(values)
    else:
        lo, hi = xlim
    step = (hi - lo) / bins or 1
    counts = [0] * bins
    for v in values:
        if v < lo or v > hi:
            continue
        i = min(int((v - lo) / step), bins - 1)
        counts[i] += 1
    top = max(counts) * 1.12 or 1
    frame, (x0, x1, y0, y1) = _axes(width, height, (lo, hi), (0, top),
                                    xlabel, ylabel, xticks=xticks,
                                    xticklabels=not bin_labels)
    body = []
    bw = (x1 - x0) / bins
    for i, c in enumerate(counts):
        x = x0 + i * bw
        h = abs(_scale(c, 0, top, y0, y1) - y0)
        body.append(f'<rect x="{x + 1:.1f}" y="{y0 - h:.1f}" width="{bw - 2:.1f}" '
                    f'height="{h:.1f}" fill="{color}" fill-opacity="0.75" rx="2">'
                    f'<title>{_fmt(lo + i * step)}~{_fmt(lo + (i + 1) * step)}{range_unit}：{c} {unit}</title>'
                    f'</rect>')
        if show_counts:
            ty = y0 - h - 4 if h > 12 else y0 - 4
            body.append(f'<text x="{x + bw / 2:.1f}" y="{ty:.1f}" text-anchor="middle" '
                        f'font-size="9.5" fill="{MUTED if h <= 12 else INK}">{c}</text>')
        if bin_labels:
            if hi <= 1:
                bl = f"{lo + i * step:.1f}–{lo + (i + 1) * step:.1f}"
            else:
                bl = f"{_fmt(lo + i * step)}–{_fmt(lo + (i + 1) * step)}"
            body.append(f'<text x="{x + bw / 2:.1f}" y="{y0 + 17:.1f}" text-anchor="middle" '
                        f'font-size="8.8" fill="{MUTED}">{bl}</text>')
    for m, label in (marks or []):
        if lo <= m <= hi:
            x = _scale(m, lo, hi, x0, x1)
            body.append(f'<line x1="{x:.1f}" y1="{y0}" x2="{x:.1f}" y2="{y1}" '
                        f'stroke="#ef4444" stroke-width="1.6" stroke-dasharray="5 4"/>')
            body.append(f'<text x="{x + 5:.1f}" y="{y1 + 12}" font-size="11" '
                        f'fill="#ef4444">{label}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{frame}{"".join(body)}</svg>')

def heatmap(rows, cols, matrix, width=620, height=340, unit="", fmt="{:.1f}"):
    vals = [v for r in matrix for v in r if v is not None]
    vmin, vmax = min(vals), max(vals)
    l, t = 74, 34
    cw = (width - l - 14) / len(cols)
    ch = (height - t - 30) / len(rows)
    body = []
    for j, c in enumerate(cols):
        body.append(f'<text x="{l + cw * (j + 0.5):.1f}" y="{t - 12}" '
                    f'text-anchor="middle" font-size="11" fill="{INK}">{c}</text>')
    for i, r in enumerate(rows):
        body.append(f'<text x="{l - 10}" y="{t + ch * (i + 0.5) + 4:.1f}" '
                    f'text-anchor="end" font-size="11" fill="{INK}">{r}</text>')
        for j in range(len(cols)):
            v = matrix[i][j]
            if v is None:
                body.append(f'<rect x="{l + cw * j:.1f}" y="{t + ch * i:.1f}" '
                            f'width="{cw - 2:.1f}" height="{ch - 2:.1f}" fill="#f3f4f6"/>')
                continue
            k = (v - vmin) / (vmax - vmin) if vmax > vmin else 0.5
                        
            if k < 0.5:
                c1, c2, kk = (219, 234, 254), (254, 240, 138), k * 2
            else:
                c1, c2, kk = (254, 240, 138), (239, 68, 68), (k - 0.5) * 2
            rgb = tuple(int(a + (b - a) * kk) for a, b in zip(c1, c2))
            fill = "#%02x%02x%02x" % rgb
            dark = k > 0.55
            body.append(
                f'<rect x="{l + cw * j:.1f}" y="{t + ch * i:.1f}" '
                f'width="{cw - 2:.1f}" height="{ch - 2:.1f}" fill="{fill}" rx="2">'
                f'<title>{r} · {cols[j]}：{fmt.format(v)}{unit}</title></rect>')
            body.append(f'<text x="{l + cw * (j + 0.5):.1f}" '
                        f'y="{t + ch * (i + 0.5) + 4:.1f}" text-anchor="middle" '
                        f'font-size="11" fill="{"#ffffff" if dark else INK}">'
                        f'{fmt.format(v)}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{"".join(body)}</svg>')

def stacked_bar(categories, series, width=620, height=350, ylabel="人数", percent=False):
    totals = [sum(s[1][i] for s in series) for i in range(len(categories))]
    top = max(totals) * 1.12 or 1
    frame, (x0, x1, y0, y1) = _axes(width, height, (0, len(categories)), (0, top),
                                    "", ylabel, pad=(52, 18, 82, 24),
                                    xticks=[], xticklabels=False)
    body, slot = [], (x1 - x0) / len(categories)
    wide = width >= 900
    cat_fs = 11 if wide else 8.8
    seg_fs = 10 if wide else 9.5
    thin_fs = 10 if wide else 9.2
    total_fs = 11 if wide else 10
    for i, cat in enumerate(categories):
        cx = x0 + slot * (i + 0.5)
        bw = min(38, slot * 0.58)
        acc = 0
        for name, vals, color in series:
            v = vals[i]
            if not v:
                continue
            h = abs(_scale(acc + v, 0, top, y0, y1) - _scale(acc, 0, top, y0, y1))
            y = _scale(acc + v, 0, top, y0, y1)
            body.append(f'<rect x="{cx - bw / 2:.1f}" y="{y:.1f}" width="{bw:.1f}" '
                        f'height="{h:.1f}" fill="{color}" rx="1">'
                        f'<title>{cat} · {name}：{v}{"%" if percent else " 人"}</title></rect>')
            ly = min(max(y + h / 2 + 3, y1 + 10), y0 - 8)                   
            if h >= 14:
                body.append(f'<text x="{cx:.1f}" y="{ly:.1f}" '
                            f'text-anchor="middle" font-size="{seg_fs}" fill="#fff">{v}</text>')
            else:
                                           
                if cx < x0 + (x1 - x0) * 0.72:
                    tx, anchor = cx + bw / 2 + 4, "start"
                    line_x2 = tx - 2
                else:
                    tx, anchor = cx - bw / 2 - 4, "end"
                    line_x2 = tx + 2
                body.append(f'<line x1="{cx + (bw / 2 if anchor == "start" else -bw / 2):.1f}" '
                            f'y1="{ly - 3:.1f}" x2="{line_x2:.1f}" y2="{ly - 3:.1f}" '
                            f'stroke="{MUTED}" stroke-width="0.7"/>')
                body.append(f'<text x="{tx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
                            f'font-size="{thin_fs}" fill="{INK}" stroke="#ffffff" '
                            f'stroke-width="2.2" paint-order="stroke">{v}</text>')
            acc += v
                       
        ty = _scale(totals[i], 0, top, y0, y1) - 6
        body.append(f'<text x="{cx:.1f}" y="{ty:.1f}" text-anchor="middle" '
                    f'font-size="{total_fs}" font-weight="600" fill="{INK}">{totals[i]}</text>')
                                          
        parts = _split_cat(cat)
        if len(parts) == 1:
            body.append(f'<text x="{cx:.1f}" y="{y0 + 16:.1f}" text-anchor="middle" '
                        f'font-size="{cat_fs}" fill="{INK}">{cat}</text>')
        else:
            body.append(f'<text x="{cx:.1f}" y="{y0 + 14:.1f}" text-anchor="middle" '
                        f'font-size="{cat_fs}" fill="{INK}">'
                        f'<tspan x="{cx:.1f}" dy="0">{parts[0]}</tspan>'
                        f'<tspan x="{cx:.1f}" dy="10">{parts[1]}</tspan></text>')
    lx = x0
    for name, _, color in series:
        body.append(f'<rect x="{lx}" y="{height - 18}" width="11" height="11" fill="{color}" rx="2"/>')
        body.append(f'<text x="{lx + 16}" y="{height - 8}" font-size="11" fill="{MUTED}">{name}</text>')
        lx += 22 + len(name) * 12
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{frame}{"".join(body)}</svg>')

def radar(axes, series, size=380, max_value=100):
    cx = cy = size / 2
    R = size / 2 - 70
    n = len(axes)
    ang = [math.pi * 2 * i / n - math.pi / 2 for i in range(n)]
    body = []

    def _label_lines(s):
        if len(s) <= 4:
            return [s]
        if s.startswith("Python"):
            return ["Python", s[6:]]
        if len(s) == 5:
            return [s[:3], s[3:]]
        return [s[:4], s[4:]]
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{cx + R * ring * math.cos(a):.1f},{cy + R * ring * math.sin(a):.1f}"
                       for a in ang)
        body.append(f'<polygon points="{pts}" fill="none" stroke="{GRID}"/>')
    for i, a in enumerate(ang):
        body.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + R * math.cos(a):.1f}" '
                    f'y2="{cy + R * math.sin(a):.1f}" stroke="{GRID}"/>')
        lx, ly = cx + (R + 22) * math.cos(a), cy + (R + 22) * math.sin(a)
        anchor = "middle" if abs(math.cos(a)) < 0.3 else ("start" if math.cos(a) > 0 else "end")
        lines = _label_lines(axes[i])
        for k, line in enumerate(lines):
            ty = ly + 4 if len(lines) == 1 else ly - 2 + k * 13
            body.append(f'<text x="{lx:.1f}" y="{ty:.1f}" text-anchor="{anchor}" '
                        f'font-size="11.5" fill="{INK}">{line}</text>')
    for name, vals, color in series:
        pts = " ".join(
            f"{cx + R * (v / max_value) * math.cos(ang[i]):.1f},"
            f"{cy + R * (v / max_value) * math.sin(ang[i]):.1f}"
            for i, v in enumerate(vals))
        body.append(f'<polygon points="{pts}" fill="{color}" fill-opacity="0.18" '
                    f'stroke="{color}" stroke-width="2">'
                    f'<title>{name}</title></polygon>')
        for i, v in enumerate(vals):
            body.append(f'<circle cx="{cx + R * (v / max_value) * math.cos(ang[i]):.1f}" '
                        f'cy="{cy + R * (v / max_value) * math.sin(ang[i]):.1f}" '
                        f'r="3" fill="{color}"><title>{name} · {axes[i]}：{_fmt(v)}</title></circle>')
    lx = 16
    for name, _, color in series:
        body.append(f'<rect x="{lx}" y="{size - 18}" width="11" height="11" fill="{color}" rx="2"/>')
        body.append(f'<text x="{lx + 16}" y="{size - 8}" font-size="11.5" fill="{MUTED}">{name}</text>')
        lx += 26 + len(name) * 13
    return (f'<svg viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{"".join(body)}</svg>')

def funnel(stages, width=560, height=300):
    top = stages[0][1] or 1
    body, y = [], 16
    bh = (height - 24) / len(stages) - 8
    max_w = width - 150 - 120                           
    for i, (name, v) in enumerate(stages):
        w = max_w * (v / top)
        x = 150 + (max_w - w) / 2
        color = PALETTE[i % len(PALETTE)]
        body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 4):.1f}" height="{bh:.1f}" '
                    f'fill="{color}" fill-opacity="0.85" rx="4">'
                    f'<title>{name}：{v} 人（{v / top * 100:.1f}%）</title></rect>')
        body.append(f'<text x="140" y="{y + bh / 2 + 4:.1f}" text-anchor="end" '
                    f'font-size="12" fill="{INK}">{name}</text>')
        label = f"{v} 人 · {v / top * 100:.0f}%"
        tw = sum(12 if ord(ch) > 127 else 7 for ch in label)
        tx = x + max(w, 4) + 10
        if tx + tw > width - 4:                              
            tx, anchor, fill = x + max(w, 4) - 8, "end", "#ffffff"
        else:
            anchor, fill = "start", MUTED
        body.append(f'<text x="{tx:.1f}" y="{y + bh / 2 + 4:.1f}" text-anchor="{anchor}" '
                    f'font-size="12" fill="{fill}">{label}</text>')
        y += bh + 8
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{"".join(body)}</svg>')

def grouped_bar(categories, series, width=620, height=310, ylabel="", unit=""):
    allv = [v for _, vals, _ in series for v in vals]
    lo = min(0, min(allv))
    hi = max(allv) * 1.15 or 1
    frame, (x0, x1, y0, y1) = _axes(width, height, (0, len(categories)), (lo, hi),
                                    "", ylabel, pad=(56, 18, 46, 24),
                                    xticks=[], xticklabels=False)
    body, slot = [], (x1 - x0) / len(categories)
    gw = slot * 0.62
    bw = gw / len(series)
    for i, cat in enumerate(categories):
        gx = x0 + slot * (i + 0.5) - gw / 2
        for k, (name, vals, color) in enumerate(series):
            v = vals[i]
            y = _scale(v, lo, hi, y0, y1)
            h = abs(y - _scale(0, lo, hi, y0, y1))
            body.append(f'<rect x="{gx + bw * k:.1f}" y="{min(y, _scale(0, lo, hi, y0, y1)):.1f}" '
                        f'width="{bw - 3:.1f}" height="{max(h, 0):.1f}" fill="{color}" rx="2">'
                        f'<title>{cat} · {name}：{_fmt(v)}{unit}</title></rect>')
        body.append(f'<text x="{x0 + slot * (i + 0.5):.1f}" y="{y0 + 16}" '
                    f'text-anchor="middle" font-size="11.5" fill="{INK}">{cat}</text>')
    lx = x0
    for name, _, color in series:
        body.append(f'<rect x="{lx}" y="{height - 16}" width="11" height="11" fill="{color}" rx="2"/>')
        body.append(f'<text x="{lx + 16}" y="{height - 6}" font-size="11" fill="{MUTED}">{name}</text>')
        lx += 24 + len(name) * 12
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img">{frame}{"".join(body)}</svg>')

def donut_chart(items, size=172, thickness=22):
    import math as _m
    total = sum(v for _, v, _ in items) or 1
    width, height = 430, 200
    cx = size / 2 + 2
    cy = height / 2
    R = size / 2 - 10
    r = R - thickness
    body = [
        f'<circle cx="{cx}" cy="{cy}" r="{(R + r) / 2:.1f}" fill="none" '
        f'stroke="#eef2f6" stroke-width="{thickness}"/>'
    ]
    ang = -_m.pi / 2
    for name, v, color in items:
        if not v:
            continue
        sweep = _m.pi * 2 * v / total
        gap = min(0.018, sweep * 0.08)
        a0, a1 = ang + gap / 2, ang + sweep - gap / 2
        if a1 <= a0:
            a1 = a0 + 0.002
        large = 1 if sweep > _m.pi else 0
        x0, y0 = cx + R * _m.cos(a0), cy + R * _m.sin(a0)
        x1, y1 = cx + R * _m.cos(a1), cy + R * _m.sin(a1)
        x2, y2 = cx + r * _m.cos(a1), cy + r * _m.sin(a1)
        x3, y3 = cx + r * _m.cos(a0), cy + r * _m.sin(a0)
        body.append(
            f'<path d="M{x0:.1f},{y0:.1f} A{R:.1f},{R:.1f} 0 {large} 1 {x1:.1f},{y1:.1f} '
            f'L{x2:.1f},{y2:.1f} A{r:.1f},{r:.1f} 0 {large} 0 {x3:.1f},{y3:.1f} Z" '
            f'fill="{color}" stroke="#ffffff" stroke-width="1.6">'
            f'<title>{name}：{v} 人（{v / total * 100:.1f}%）</title></path>')
        ang += sweep
    body.append(f'<text x="{cx}" y="{cy - 2}" text-anchor="middle" font-size="25" '
                f'fill="{INK}" font-weight="600">{total}</text>')
    body.append(f'<text x="{cx}" y="{cy + 19}" text-anchor="middle" font-size="11" '
                f'fill="{MUTED}">学生</text>')
    lx = size + 30
    ly = 44
    for name, v, color in items:
        body.append(f'<rect x="{lx}" y="{ly - 9}" width="9" height="9" fill="{color}" rx="2"/>')
        body.append(f'<text x="{lx + 18}" y="{ly}" font-size="12.5" fill="{INK}">{name}</text>')
        body.append(f'<text x="{lx + 18}" y="{ly + 18}" font-size="11" fill="{MUTED}">'
                    f'{v} 人 · {v / total * 100:.1f}%</text>')
        ly += 36
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="{FONT}" role="img" '
            f'style="display:block;width:100%;max-width:460px;height:auto;margin:0 auto">'
            f'{"".join(body)}</svg>')
