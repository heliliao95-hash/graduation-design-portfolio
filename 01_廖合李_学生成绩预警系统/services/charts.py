from html import escape

def _fmt(v):
    if isinstance(v, float):
        return f"{v:.0f}" if abs(v) >= 10 else f"{v:.2f}"
    return str(v)

def bar_chart(labels, values, width=560, height=260, color="#2563eb", max_value=None):
    labels = [str(x) for x in labels]
    values = [float(x) for x in values]
    n = max(len(values), 1)
    max_value = max_value or max(values + [1])
    left, right, top, bottom = 48, 16, 18, 42
    plot_w = width - left - right
    plot_h = height - top - bottom
    slot = plot_w / n
    bar_w = min(34, slot * 0.55)
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart-svg" role="img">']
    for i in range(5):
        y = top + plot_h - plot_h * i / 4
        val = max_value * i / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e6edf7" stroke-width="1"/>')
        parts.append(f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" class="chart-axis">{val:.0f}</text>')
    for i, (lab, val) in enumerate(zip(labels, values)):
        h = plot_h * val / max_value if max_value else 0
        x = left + slot * i + (slot - bar_w) / 2
        y = top + plot_h - h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{max(h,0):.1f}" rx="6" fill="{color}" opacity="0.92"/>')
        parts.append(f'<text x="{x+bar_w/2:.1f}" y="{y-6:.1f}" text-anchor="middle" class="chart-value">{_fmt(val)}</text>')
        parts.append(f'<text x="{x+bar_w/2:.1f}" y="{height-16}" text-anchor="middle" class="chart-label">{escape(lab)}</text>')
    parts.append("</svg>")
    return "".join(parts)

def donut_chart(items, size=210, thickness=26):
                                    
    total = sum(float(v) for _, v, _ in items) or 1
    r = (size - thickness) / 2 - 6
    cx = cy = size / 2
    parts = [f'<svg viewBox="0 0 {size} {size}" class="donut-svg" role="img">']
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#eef3fb" stroke-width="{thickness}"/>')
    offset = 0.0
    for label, value, color in items:
        pct = float(value) / total * 100
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{thickness}" '
            f'pathLength="100" stroke-dasharray="{pct:.2f} {100-pct:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})" stroke-linecap="butt"/>'
        )
        offset += pct
    parts.append(f'<text x="{cx}" y="{cy-2}" text-anchor="middle" class="donut-total">{int(total)}</text>')
    parts.append(f'<text x="{cx}" y="{cy+18}" text-anchor="middle" class="donut-sub">学生总数</text>')
    parts.append("</svg>")
    return "".join(parts)

def line_chart(series, width=560, height=270, x_label="假阳性率", y_label="召回率"):
                                                 
    left, right, top, bottom = 50, 18, 18, 44
    plot_w = width - left - right
    plot_h = height - top - bottom
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart-svg" role="img">']
    for i in range(5):
        x = left + plot_w * i / 4
        y = top + plot_h - plot_h * i / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e6edf7" stroke-width="1"/>')
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top+plot_h}" stroke="#f0f4fa" stroke-width="1"/>')
        parts.append(f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" class="chart-axis">{i/4:.1f}</text>')
        parts.append(f'<text x="{x:.1f}" y="{height-18}" text-anchor="middle" class="chart-axis">{i/4:.1f}</text>')
    parts.append(f'<text x="{left+plot_w/2}" y="{height-2}" text-anchor="middle" class="chart-label">{escape(x_label)}</text>')
    parts.append(f'<text x="14" y="{top+plot_h/2}" text-anchor="middle" class="chart-label" transform="rotate(-90 14 {top+plot_h/2})">{escape(y_label)}</text>')
    legend = []
    for idx, s in enumerate(series):
        pts = s["points"]
        d = " ".join(
            f'{"M" if i == 0 else "L"}{left + plot_w * float(x):.1f},{top + plot_h - plot_h * float(y):.1f}'
            for i, (x, y) in enumerate(pts)
        )
        parts.append(f'<path d="{d}" fill="none" stroke="{s["color"]}" stroke-width="2.4" stroke-linejoin="round"/>')
        legend.append((s["name"], s["color"]))
                         
    lx = left + 12
    ly = top + 8
    for name, color in legend:
        parts.append(f'<line x1="{lx}" y1="{ly}" x2="{lx+18}" y2="{ly}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{lx+24}" y="{ly+4}" class="chart-legend">{escape(name)}</text>')
        lx += 24 + len(name) * 12 + 18
    parts.append("</svg>")
    return "".join(parts)

def feature_bars(items, width=560, height=280, color="#2563eb"):
                                 
    items = items[:8]
    left, right, top, bottom = 100, 60, 16, 24
    plot_w = width - left - right
    row_h = (height - top - bottom) / max(len(items), 1)
    max_v = max([float(i["importance"]) for i in items] + [0.01])
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart-svg" role="img">']
    for idx, item in enumerate(items):
        v = float(item["importance"])
        y = top + idx * row_h + row_h * 0.22
        h = row_h * 0.56
        w = plot_w * v / max_v
        parts.append(f'<text x="{left-10}" y="{y+h*0.72:.1f}" text-anchor="end" class="chart-label">{escape(item["name"])}</text>')
        parts.append(f'<rect x="{left}" y="{y:.1f}" width="{plot_w}" height="{h:.1f}" rx="5" fill="#eef3fb"/>')
        parts.append(f'<rect x="{left}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="5" fill="{color}" opacity="0.9"/>')
        parts.append(f'<text x="{left+w+8:.1f}" y="{y+h*0.72:.1f}" class="chart-value">{v*100:.1f}%</text>')
    parts.append("</svg>")
    return "".join(parts)

def risk_gauge(prob, size=150, high=0.77, mid=0.65):
    prob = max(0.001, min(0.999, float(prob)))
    color = "#dc2626" if prob >= high else "#f59e0b" if prob >= mid else "#2563eb"
    r = size / 2 - 12
    cx = cy = size / 2
    circumference = 2 * 3.1415926 * r
    dash = circumference * prob
    parts = [f'<svg viewBox="0 0 {size} {size}" class="gauge-svg" role="img">']
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#eef3fb" stroke-width="12"/>')
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="12" '
        f'stroke-dasharray="{dash:.1f} {circumference-dash:.1f}" stroke-linecap="round" '
        f'transform="rotate(-90 {cx} {cy})"/>'
    )
    parts.append(f'<text x="{cx}" y="{cy+2}" text-anchor="middle" class="gauge-num">{prob*100:.1f}%</text>')
    parts.append(f'<text x="{cx}" y="{cy+22}" text-anchor="middle" class="gauge-label">挂科风险</text>')
    parts.append("</svg>")
    return "".join(parts)
