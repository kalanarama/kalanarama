"""Draw the manually curated technology stack and the transparent section rule."""

import math
import re
from functools import lru_cache
from xml.etree import ElementTree

from . import graphics as g

ICON_FILES = {
    "Java": "Java-Dark",
    "Python": "Python-Dark",
    "PHP": "PHP-Dark",
    "Dart": "Dart-Dark",
    "JavaScript": "JavaScript",
    "HTML5": "HTML",
    "HTML": "HTML",
    "CSS3": "CSS",
    "CSS": "CSS",
    "MySQL": "MySQL-Dark",
    "Laravel": "Laravel-Dark",
    "Flutter": "Flutter-Dark",
    "Bootstrap": "Bootstrap",
    "jQuery": "JQuery",
    "Git": "Git",
    "GitHub": "Github-Dark",
    "Visual Studio Code": "VSCode-Dark",
    "Android Studio": "AndroidStudio-Dark",
    "Figma": "Figma-Dark",
}
FOCUS = "Software Development · Continuous Learning"
SKILL_REV = "7f7e691e71aec64e8354bf697835e009d1ad80f8"
SIDE, GAP = 46, 8


def entries(cfg):
    selected = cfg["technology"]
    if selected and not isinstance(selected[0], dict):
        # A V2/V3 configuration can still be opened and rendered with the new generator.
        flat = [name for row in selected for name in row] if isinstance(selected[0], list) else selected
        items = []
        for i, name in enumerate(flat):
            stem = ICON_FILES.get(name, name)
            items.append(
                {
                    "name": name,
                    "icon": "skill:" + stem,
                    "color": g.BRANDS.get(name, ("", "#86bddd"))[1],
                    "orbit": 1 + i // 6,
                }
            )
        return items
    seen = set()
    for it in selected:
        name = it["name"]
        if not name.strip() or name.casefold() in seen:
            raise ValueError("Technology names must be non-empty and unique")
        if type(it["orbit"]) is not int or it["orbit"] < 1:
            raise ValueError("An orbit is a positive integer")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", it["color"]):
            raise ValueError("Use a six-digit planet color")
        icon_location(it["icon"])
        seen.add(name.casefold())
    return selected


def group_rows(items):
    if not items:
        return []
    nrows = math.ceil(len(items) / 7)
    base, extra = divmod(len(items), nrows)
    result = []
    start = 0
    for row in range(nrows):
        end = start + base + (row < extra)
        result.append(items[start:end])
        start = end
    return result


def configured_rows(cfg):
    selected = cfg["technology"]
    items = entries(cfg)
    if selected and isinstance(selected[0], list):
        cursor = iter(items)
        return [[next(cursor) for _ in row] for row in selected if row]
    return group_rows(items)


def rows(cfg):
    return [[it["name"] for it in row] for row in configured_rows(cfg)]


def badges(cfg):
    if "badges" in cfg and (not cfg["technology"] or not isinstance(cfg["technology"][0], dict)):
        return cfg["badges"]
    return [it["badge"] for it in entries(cfg) if it.get("badge")]


def icon_location(ref):
    kind, sep, stem = ref.partition(":")
    if (
        not sep
        or kind not in {"skill", "devicon", "bundled"}
        or not re.fullmatch(r"[A-Za-z0-9_+.-]+", stem)
        or stem in (".", "..")
    ):
        raise ValueError(f"Unknown technology icon reference {ref!r}")
    folder = "logos" if kind == "devicon" else "skill-icons"
    return kind, stem, g.ART / folder / (stem + ".svg")


def ensure_icons(cfg, offline):
    from .github_data import request

    for tech in entries(cfg):
        kind, stem, dest = icon_location(tech["icon"])
        if dest.is_file():
            continue
        if offline or kind == "bundled":
            raise ValueError(f"Missing cached icon {dest.name} for {tech['name']}")
        if kind == "devicon":
            g.ensure_logos([stem], False)
            continue
        raw = request(
            f"https://raw.githubusercontent.com/tandpfun/skill-icons/{SKILL_REV}/icons/{stem}.svg"
        )
        if len(raw) > 500000 or ElementTree.fromstring(raw).tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError(f"Invalid upstream SVG for {stem}")
        dest.write_bytes(raw)


@lru_cache(maxsize=128)
def tile_uri(ref):
    kind, _, p = icon_location(ref)
    raw = p.read_bytes()
    if kind == "devicon":
        mark = g.inline_image(41, 41, 174, 174, g.data_uri(raw, "image/svg+xml"))
        raw = g.svg(256, 256, p.stem, g.box(0, 0, 256, 256, "#242938", radius=60) + mark).encode()
    return g.data_uri(raw, "image/svg+xml")


def logos(cfg):
    groups = configured_rows(cfg)
    width = max(map(len, groups), default=1) * (SIDE + GAP) - GAP
    height = max(len(groups), 1) * (SIDE + GAP) - GAP
    artwork = []
    for index, row in enumerate(groups):
        left = (width - (len(row) * (SIDE + GAP) - GAP)) / 2
        for column, tech in enumerate(row):
            artwork.append(
                g.inline_image(
                    left + column * (SIDE + GAP),
                    index * (SIDE + GAP),
                    SIDE,
                    SIDE,
                    tile_uri(tech["icon"]),
                )
            )
    title = " · ".join(", ".join(it["name"] for it in row) for row in groups)
    return width, g.svg(width, height, title, "".join(artwork))


def badge_spec(spec):
    label = spec["label"].strip().upper()
    bg = spec["color"]
    if not label or not re.fullmatch(r"#[0-9A-Fa-f]{6}", bg):
        raise ValueError("Provide a label and a six-digit hex badge color")
    # Pick the higher WCAG contrast for small uppercase type, even after custom color edits.
    rgb = [channel / 255 for channel in g.rgb(bg)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    lum = sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))
    ink = "#ffffff" if 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 else "#000000"
    width = round(23 + len(label) * 7.8)
    body = f'<rect width="{width}" height="25" fill="{bg}"/>'
    body += (
        f'<text x="50%" y="16.6" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" '
        f'font-weight="bold" font-size="10" letter-spacing="0.8" fill="{ink}">{g.esc(label)}</text>'
    )
    return label, width, g.svg(width, 25, label, body)


def divider(mobile=False, motion=True):
    w = 380 if mobile else 848
    left, right = (10, 370) if mobile else (22, 826)

    def x(f):
        return round(left + f * (right - left), 1)

    # A hairline trace with solder gaps and two one-pixel steps in its central run.
    route = f"M{x(0)} 9H{x(0.138)} M{x(0.15)} 9H{x(0.352)}l2 -1h{x(0.382) - x(0.352) - 2:.1f}l2 1h{x(0.425) - x(0.382) - 2:.1f}l2 1H{x(0.475)}l2 -1H{x(0.552)} M{x(0.572)} 9H{x(0.705)} M{x(0.726)} 9H{x(1)}"
    defs = (
        f'<linearGradient id="neon" gradientUnits="userSpaceOnUse" x1="{left}" x2="{right}">'
        + "".join(
            f'<stop offset="{at}" stop-color="{color}"/>'
            for at, color in [
                ("0", "#60e0ec"),
                (".16", "#8dd3f5"),
                (".33", "#906dff"),
                (".5", "#8de7f1"),
                (".67", "#9974f9"),
                (".83", "#78bdf1"),
                ("1", "#68dedb"),
            ]
        )
        + '</linearGradient><linearGradient id="wake"><stop stop-color="#8dcafb" stop-opacity="0"/>'
        '<stop offset=".82" stop-color="#b8f8ff" stop-opacity=".86"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        f'<mask id="segments" maskUnits="userSpaceOnUse" x="0" y="2" width="{w}" height="14">'
        f'<path d="{route}" fill="none" stroke="white" stroke-width="3"/></mask>'
    )
    body = (
        f'<path d="{route}" fill="none" stroke="url(#neon)" stroke-opacity=".14" stroke-width="3.2"/>'
        f'<path d="{route}" fill="none" stroke="url(#neon)" stroke-width="1.05"/>'
    )
    if motion:
        tail = 35 if mobile else 72
        body += (
            f'<g mask="url(#segments)"><g><animateTransform attributeName="transform" type="translate" '
            f'values="{-tail} 0;{w + tail} 0" dur="6.4s" repeatCount="indefinite"/>'
            f'<rect x="{-tail}" y="6" width="{tail}" height="6" fill="url(#wake)"/>'
            '<circle cx="-3" cy="9" r="1.45" fill="#e2fdff"/></g></g>'
        )
    for point in (left, right):
        body += f'<path d="M{point - 5} 9l5 -3.5 5 3.5 -5 3.5Z" fill="#0ce5a5"/>'
        body += f'<path d="M{point - 2.4} 9l2.4 -1.7 2.4 1.7 -2.4 1.7Z" fill="#77ffcd"/>'
    return g.svg(w, 18, "Neon divider", '<g transform="translate(0 .5)">' + body + "</g>", defs)
