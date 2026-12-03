"""Data-driven scenes. SVG animations have a meaningful first frame and no script."""

import math
import random
from collections import defaultdict
from datetime import date, timedelta

from .graphics import box, circle, mix, path, pixel, svg, txt


def stars(w, h, count, seed):
    r = random.Random(seed)
    return "".join(
        circle(
            r.uniform(12, w - 12),
            r.uniform(11, h - 11),
            r.choice([0.5, 0.65, 0.9, 1.15]),
            r.choice(["#49556e", "#333d50", "#67788a", "#263247"]),
        )
        for _ in range(count)
    )


def sequence(attribute, values, duration, keys=None, mode="linear"):
    ts = f' keyTimes="{";".join(f"{t:.6f}" for t in keys)}"' if keys else ""
    return (
        f'<animate attributeName="{attribute}" values="{";".join(map(str, values))}" '
        f'dur="{duration}s" calcMode="{mode}"{ts} repeatCount="indefinite"/>'
    )


def translate(points, duration, keys=None):
    vs = ";".join(f"{x:.2f} {y:.2f}" for x, y in points)
    ts = f' keyTimes="{";".join(f"{t:.6f}" for t in keys)}"' if keys else ""
    return (
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="{vs}" dur="{duration}s"{ts} repeatCount="indefinite"/>'
    )


def calendar_grid(days):
    pairs = sorted((date.fromisoformat(day), n) for day, n in days.items())
    start = pairs[0][0] - timedelta(days=(pairs[0][0].weekday() + 1) % 7)
    return [((d - start).days // 7, (d.weekday() + 1) % 7, d, n) for d, n in pairs]


def polygon(points, color, extra=""):
    s = " ".join(f"{a:.2f},{b:.2f}" for a, b in points)
    return f'<polygon points="{s}" fill="{color}" {extra}/>'


def city(d, mobile=False):
    w, h = (420, 343) if mobile else (848, 364)
    grid = calendar_grid(d["days"])
    vals = list(d["days"].values())
    peak = max(vals)
    active = sum(v > 0 for v in vals)
    total = sum(vals)
    first_peak = next(iter(day for day, n in sorted(d["days"].items()) if n == peak))
    x0, y0, ux, uy, vx, vy = (61, 155, 6.57, 2.48, -5.4, 2.9) if mobile else (305, 50, 9.68, 4.48, -8.4, 4.55)
    base = (
        '<linearGradient id="sea" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#073135"/>'
        '<stop offset=".55" stop-color="#104d4b"/><stop offset="1" stop-color="#063b3d"/></linearGradient>'
        '<radialGradient id="mist"><stop stop-color="#25766a" stop-opacity=".34"/>'
        '<stop offset="1" stop-color="#195849" stop-opacity="0"/></radialGradient>'
    )
    out = (
        box(0, 0, w, h, "url(#sea)", radius=12)
        + f'<ellipse cx="{w * 0.72}" cy="{h * 0.62}" rx="{w * 0.46}" ry="{h * 0.57}" fill="url(#mist)"/>'
    )
    x = 20 if mobile else 26
    out += pixel(x, 27 if mobile else 33, "Contribution City", 11 if mobile else 13, "#9ce2d0")
    out += pixel(x, 65 if mobile else 84, str(total), 39 if mobile else 52, "#d4fff0")
    out += txt(x, 84 if mobile else 111, "contributions in the last year", 11 if mobile else 14, "#c8ede2")
    if mobile:
        out += txt(246, 37, f"{active} active days", 12, "#d3fae9")
        out += txt(246, 57, f"Busiest day  {peak}", 12, "#d3fae9")
        out += txt(246, 75, first_peak, 10, "#9bc5ba")
    else:
        out += txt(x, 145, f"{active} active days", 14, "#a9dfd1")
        out += txt(x, 167, f"Busiest day  {peak}", 14, "#a9dfd1")
        out += txt(x, 185, first_peak, 11, "#91c8b9")
    # Sorted back to front in projected depth. Missing dates at either edge have no tile.
    for week, weekday, day, n in sorted(grid, key=lambda r: r[0] * uy + r[1] * vy):
        ox = x0 + ux * week + vx * weekday
        oy = y0 + uy * week + vy * weekday
        a = (ox, oy)
        b = (ox + ux * 0.91, oy + uy * 0.91)
        c = (b[0] + vx * 0.91, b[1] + vy * 0.91)
        dd = (ox + vx * 0.91, oy + vy * 0.91)
        z = (1.6 if mobile else 2.1) + ((51 if mobile else 100) * math.sqrt(n / max(1, peak)) if n else 0)
        top = [(x, y - z) for x, y in (a, b, c, dd)]
        amt = math.sqrt(n / max(1, peak)) if n else 0
        roof = mix("#2b7772", "#c0fbe2", 0.35 + 0.65 * amt) if n else "#276763"
        left = mix("#287b76", "#6bc6b2", amt) if n else "#1c514f"
        right = mix("#206360", "#4ba39b", amt) if n else "#164845"
        cub = (
            polygon([top[2], top[3], dd, c], left)
            + polygon([top[1], top[2], c, b], right)
            + polygon(top, roof)
        )
        if n and z > 9:
            for layer in range(5, int(z - 1), 5 if mobile else 7):
                cub += path(
                    f"M{top[3][0] + 1:.2f} {top[3][1] + layer:.2f}l{ux * 0.59:.2f} {uy * 0.59:.2f}",
                    extra='stroke="#b1ede0" stroke-width=".85" opacity=".47" stroke-dasharray="1.2 1.6"',
                )
            cub += path(
                f"M{top[2][0]:.2f} {top[2][1]:.2f}v{z:.2f}",
                extra='stroke="#b8f6dc" opacity=".46" stroke-width=".7"',
            )
        out += f"<g><title>{day.isoformat()} · {n}</title>{cub}</g>"
    dates = sorted(d["days"])
    out += txt(x, h - 19, "@" + d["username"], 11, "#a9dcca") + txt(
        w - 16, h - 19, dates[0] + " — " + dates[-1], 10, "#a4cfc4", "end"
    )
    return svg(w, h, "The city I built this year", out, base)


def ship():
    # An original pixel ship. Its animated exhaust shares the ship's local coordinates.
    p = path("M0 -14h2v4h2v5h2v4h2v5h3v5H6v-2H3v-2h-6v2h-3v2h-5V4h3v-5h2v-4h2v-5h2z", "#26599c")
    p += path("M0 -14h2v6h2v6h2v5h-3v-3h-6v3h-3v-5h2v-6h2v-6z", "#86d5ff")
    p += path("M0 -8h2v9H0z", "#e5fcff") + path("M-5 4h10v2H-5z", "#235092")
    p += path("M-3 7h6v6h-2v5h-2v-5h-2z", "#ef8c43") + path("M-1 7h2v6h-2z", "#ffdc65")
    return '<g shape-rendering="crispEdges">' + p + "</g>"


def arcade(d, mobile=False, motion=True):
    w, h = (420, 217) if mobile else (848, 263)
    grid = calendar_grid(d["days"])
    ncols = 1 + max(g[0] for g in grid)
    left = 12 if mobile else 43
    top = 40 if mobile else 36
    step = (w - 2 * left) / ncols
    dy = 10 if mobile else 15
    side = min(dy - 2, step - 1.8)
    base = box(0, 0, w, h, "#0b1018", radius=12) + stars(w, h, 23 if mobile else 45, 41)
    active_vals = sorted(n for _, _, _, n in grid if n)
    scale = ["#123325", "#145632", "#238247", "#49b95c"]
    xy = {}
    for week, weekday, day, n in grid:
        x = left + week * step
        y = top + weekday * dy + (dy - side) / 2
        if n:
            ix = sum(n > active_vals[round((len(active_vals) - 1) * q)] for q in (0.32, 0.63, 0.84))
            color = scale[ix]
            xy[day] = (x + side / 2, y + side / 2, n)
        else:
            color = "#172029"
        base += (
            f"<g><title>{day.isoformat()} · {n}</title>"
            + box(round(x, 2), round(y, 2), round(side, 2), round(side, 2), color, radius=1.3)
            + "</g>"
        )
    # Select spatially distinct real active days; the strongest day in each band is the target.
    bands = defaultdict(list)
    for day, (x, y, n) in xy.items():
        bands[min(7, int((x - left) / (w - 2 * left) * 8))].append((n, day, x, y))
    targets = [max(items) for _, items in sorted(bands.items())]
    if len(targets) > 2:
        targets = targets[::2] + list(reversed(targets[1::2]))
    sy = h - 43 if mobile else h - 51
    anchors = [(x, sy) for _, _, x, _ in targets] or [(w * 0.35, sy), (w * 0.65, sy)]
    cycle = 3.1 * len(anchors)
    ts = []
    pp = []
    for i, pt in enumerate(anchors):
        ts.extend([i / len(anchors), (i + 0.54) / len(anchors)])
        pp.extend([pt, pt])
    pp.append(anchors[0])
    ts.append(1.0)
    for i, (n, day, x, y) in enumerate(targets):
        ring = side * 0.72 + 2
        base += circle(x, y, ring, "none", "#4f9960", 1)
        if motion:
            count = len(targets)
            k0 = (i + 0.10) / count
            k1 = (i + 0.44) / count
            k2 = (i + 0.53) / count
            k3 = (i + 0.70) / count
            pulse = sequence("opacity", [0, 0, 0.93, 0.55, 0, 0], cycle, [0, k0, k1, k2, k3, 1])
            rr = sequence(
                "r", [ring, ring, ring, ring + 4, ring + 7, ring + 7], cycle, [0, k0, k1, k2, k3, 1]
            )
            base += f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{ring:.2f}" fill="none" stroke="#a4f0a1" opacity="0">{pulse}{rr}</circle>'
            for delay in (0, 0.075):
                start = (i + 0.1 + delay) / count
                hit = (i + 0.40 + delay) / count
                prop = sequence(
                    "y",
                    [sy - 15, sy - 15, y - 1, y - 1, sy - 15],
                    cycle,
                    [0, start, hit, (i + 0.53) / count, 1],
                )
                show = sequence(
                    "opacity",
                    [0, 0, 1, 1, 0, 0],
                    cycle,
                    [0, start, start + 0.012 / count, hit, (i + 0.53) / count, 1],
                )
                base += f'<rect x="{x - 1:.2f}" y="{sy - 15}" width="2.3" height="6" rx="1" fill="#91f5a1" opacity="0">{prop}{show}</rect>'
    x, y = anchors[0]
    base += (
        f'<g transform="translate({x:.2f} {y})">'
        + (translate(pp, cycle, ts) if motion else "")
        + ship()
        + "</g>"
    )
    return svg(w, h, "Contribution Arcade • actual public GitHub activity", base)
