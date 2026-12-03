"""A single, continuously visible technology system driven by the manual stack."""

import numpy as np

from . import arsenal
from . import graphics as g
from .orbit_layout import PERIOD, plan_layout
from .scenes import sequence, stars, translate


def repository_moons(tech, data):
    # A primary language plus positive byte counts is evidence for this one association.
    latest = sorted(
        data["repos"], key=lambda repo: (repo.get("pushed_at") or "", repo["full_name"]), reverse=True
    )
    moons = {}
    for item in tech:
        language = item.get("github_language")
        if not language:
            continue
        for repo in latest:
            name = repo["full_name"]
            if (
                not repo["fork"]
                and repo["language"] == language
                and data["repo_bytes"].get(name, {}).get(language, 0) > 0
            ):
                moons[item["name"]] = name
                break
    return moons


def travel(points, motion):
    x, y = points[0]
    animation = translate([*points, points[0]], PERIOD) if motion else ""
    return f'<g transform="translate({x:.2f} {y:.2f})">{animation}'


def meteors(pushes, width, mobile, motion):
    events = sorted({push["at"] for push in pushes if push.get("at")}, reverse=True)[:3]
    if not events:
        return ""
    # A distinct, short window per real event; no repository strings enter this artwork.
    cycle = len(events) * 11
    out = []
    for i, _ in enumerate(events):
        if not motion and i:
            continue
        start_x = width * ((0.64, 0.49, 0.72) if mobile else (0.65, 0.48, 0.73))[i]
        start_y = (21, 36, 19)[i]
        dx, dy = (56, 27) if mobile else (114, 48)
        length = 34 if mobile else 66
        slope = dy / dx
        core = (
            f'<path d="M{-length}, {-length * slope:.2f} L0,-.75 Q2,0 0,.75 Z" fill="url(#meteor-tail)"/>'
            + g.circle(0, 0, 5.1, "url(#meteor-glow)")
            + g.circle(0, 0, 1.15, "#f1faff")
        )
        if motion:
            at = 1.5 + 11 * i
            keys = [0, at / cycle, (at + 0.35) / cycle, (at + 1.16) / cycle, (at + 1.75) / cycle, 1]
            points = [(start_x + dx * t, start_y + dy * t) for t in (0, 0, 0.20, 0.67, 1, 1)]
            out.append(
                '<g data-role="meteor" opacity="0">'
                + sequence("opacity", [0, 0, 0.93, 0.82, 0, 0], cycle, keys)
                + "<g>"
                + translate(points, cycle, keys)
                + core
                + "</g></g>"
            )
        else:
            out.append(
                f'<g data-role="meteor" opacity=".72" transform="translate({start_x + dx * 0.5:.2f} {start_y + dy * 0.5:.2f})">{core}</g>'
            )
    return "".join(out)


def label(item, plan, index, motion):
    count = len(plan.lines[index])
    text = []
    for i, (line, width) in enumerate(zip(plan.lines[index], plan.widths[index])):
        y = (i - (count - 1) / 2) * (plan.font_size + 1.4)
        text.append(
            f'<text x="0" y="{y:.2f}" textLength="{width:.2f}" lengthAdjust="spacingAndGlyphs" '
            f'dominant-baseline="central" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" '
            f'font-weight="600" font-size="{plan.font_size}" fill="#eff2f7" stroke="#0a0e1b" stroke-width="2" '
            f'stroke-linejoin="round" paint-order="stroke">{g.esc(line)}</text>'
        )
    return (
        f'<g data-role="label" aria-label="{g.esc(item["name"])}">'
        + travel(plan.labels[:, index], motion)
        + "".join(text)
        + "</g></g>"
    )


def leader(plan, index, color, motion):
    offsets = plan.labels[:, index] - plan.planets[:, index]
    distance = np.linalg.norm(offsets, axis=1)
    unit = offsets / distance[:, None]
    # Terminate the hairline at the near edge of the actual text rectangle.
    reach = np.min((plan.sizes[index] / 2) / np.maximum(abs(unit), 1e-6), axis=1)
    ends = unit * np.maximum(plan.radius, distance - reach - 1.2)[:, None]
    x, y = ends[0]
    animation = ""
    if motion:
        for axis, attr in enumerate(("x2", "y2")):
            values = [f"{v:.2f}" for v in [*ends[:, axis], ends[0, axis]]]
            if len(set(values)) > 1:
                animation += sequence(attr, values, PERIOD)
    return (
        travel(plan.planets[:, index], motion) + f'<line x1="0" y1="0" x2="{x:.2f}" y2="{y:.2f}" '
        f'stroke="{color}" stroke-width=".7" opacity=".48">{animation}</line></g>'
    )


def render(cfg, data, avatar, mobile=False, motion=True):
    tech = arsenal.entries(cfg)
    plan = plan_layout(tech, mobile)
    width, height = plan.width, plan.height
    cx, cy = plan.center
    radius, sun = plan.radius, plan.avatar_radius
    moons = repository_moons(tech, data)
    defs = (
        '<radialGradient id="space"><stop stop-color="#151422"/><stop offset=".60" stop-color="#0d0f1e"/>'
        '<stop offset="1" stop-color="#060811"/></radialGradient>'
        '<radialGradient id="sun-glow"><stop stop-color="#ffc36c" stop-opacity=".79"/>'
        '<stop offset=".34" stop-color="#f5af4a" stop-opacity=".42"/><stop offset=".62" stop-color="#e79230" stop-opacity=".13"/>'
        '<stop offset="1" stop-color="#d48837" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="meteor-glow"><stop stop-color="#f5fcff"/><stop offset=".35" stop-color="#aadaff" stop-opacity=".62"/>'
        '<stop offset="1" stop-color="#8cc8ff" stop-opacity="0"/></radialGradient>'
        '<linearGradient id="meteor-tail"><stop stop-color="#739abd" stop-opacity="0"/><stop offset=".5" stop-color="#97c5ec" stop-opacity=".45"/>'
        '<stop offset="1" stop-color="#e4f6ff"/></linearGradient>'
        f'<clipPath id="avatar-clip">{g.circle(cx, cy, sun, "white")}</clipPath>'
        f'<clipPath id="logo-clip">{g.circle(0, 0, radius * 0.85, "white")}</clipPath>'
    )
    body = [
        g.box(0, 0, width, height, "url(#space)", radius=12),
        stars(width, height, 125 if mobile else 224, 380),
    ]
    for n, (rx, ry) in enumerate(plan.ellipses, 1):
        body.append(
            f'<ellipse data-role="orbit" cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry:.2f}" fill="none" stroke="#53627d" stroke-opacity=".68" stroke-width=".85" stroke-dasharray="1.5 4.5"/>'
        )
    body.extend(
        [
            g.circle(cx, cy, sun * 2.8, "url(#sun-glow)"),
            g.circle(cx, cy, sun + 2.4, "#ecb65b"),
            g.inline_image(
                cx - sun, cy - sun, sun * 2, sun * 2, avatar, 'clip-path="url(#avatar-clip)"'
            ),
            g.circle(cx, cy, sun + 3, "none", "#f9d78a", 0.8),
            g.pixel(
                15 if mobile else 23,
                25 if mobile else 29,
                "Solar System · @" + data["username"],
                10 if mobile else 12,
                "#d9dce4",
            ),
            meteors(data["pushes"], width, mobile, motion),
        ]
    )
    bodies, labels = [], []
    for i, item in enumerate(tech):
        name, color = item["name"], item["color"]
        body.append(leader(plan, i, color, motion))
        defs += (
            f'<radialGradient id="planet-{i}" cx=".30" cy=".19" r=".98">'
            f'<stop stop-color="{g.mix(color, "#ffffff", 0.66)}"/><stop offset=".55" stop-color="{color}"/>'
            f'<stop offset="1" stop-color="{g.mix(color, "#122032", 0.64)}"/></radialGradient>'
        )
        mark = (
            g.circle(0, 0, radius, f"url(#planet-{i})", g.mix(color, "#ffffff", 0.48), 0.8)
            + g.circle(0, 0, radius * 0.86, "#202638")
            + g.inline_image(
                -radius * 0.85,
                -radius * 0.85,
                radius * 1.7,
                radius * 1.7,
                arsenal.tile_uri(item["icon"]),
                'clip-path="url(#logo-clip)"',
            )
        )
        if name in moons:
            mark += (
                f'<g data-role="moon"><title>{g.esc(moons[name])}</title>'
                + g.circle(
                    radius * 0.82, -radius * 0.82, 1.55 if mobile else 2, "#e6e7e1", "#72859c", 0.55
                )
                + "</g>"
            )
        bodies.append(
            f'<g data-role="planet" data-name="{g.esc(name)}" data-orbit="{plan.rings[i] + 1}"><title>{g.esc(name)}</title>'
            + travel(plan.planets[:, i], motion)
            + mark
            + "</g></g>"
        )
        labels.append(label(item, plan, i, motion))
    body.extend(bodies)
    body.extend(labels)
    legend = "planets = technologies · meteors = activity"
    if mobile:
        body.append(g.txt(width / 2, height - (24 if moons else 14), legend, 10.2, "#b7c1ce", "middle"))
        if moons:
            body.append(g.txt(width / 2, height - 10, "moons = repositories", 10.2, "#b7c1ce", "middle"))
    else:
        if moons:
            legend += " · moons = repositories"
        body.append(g.txt(width / 2, height - 16, legend, 11, "#b7c1ce", "middle"))
    return g.svg(width, height, "Solar System · @" + data["username"], "".join(body), defs)
