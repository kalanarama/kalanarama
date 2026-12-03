"""Small, self-contained, scalable SVG primitives for the public profile."""

import base64
import hashlib
import html
import json
import math
import re
import textwrap
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "art"
INK, MUTE, TEAL, LINE = "#e6eeeb", "#a3b6b7", "#77dcb6", "#2a393d"
BG, PANEL = "#0e151b", "#131b22"
TAU = 2 * math.pi
# The mapping is explicit. Missing brand art must be supplied before publication.
BRANDS = {
    "Python": ("python", "#65aada"),
    "PHP": ("php", "#9d9cdb"),
    "Dart": ("dart", "#36c9db"),
    "Flutter": ("flutter", "#57cafa"),
    "HTML": ("html5", "#fa845a"),
    "JavaScript": ("javascript", "#f2d762"),
    "Laravel": ("laravel", "#ff7768"),
    "Blade": ("blade", "#ff7e65"),
    "Jupyter Notebook": ("jupyter", "#ffa156"),
    "C++": ("cplusplus", "#8db1fb"),
    "C": ("c", "#92bafa"),
    "CMake": ("cmake", "#b7a3ea"),
    "CSS": ("css3", "#76b3ff"),
    "TypeScript": ("typescript", "#66adfa"),
    "Swift": ("swift", "#ff9766"),
    "Kotlin": ("kotlin", "#b997fd"),
    "Java": ("java", "#eca674"),
    "Shell": ("bash", "#a0c992"),
    "Ruby": ("ruby", "#ef8d90"),
    "C#": ("csharp", "#b79efa"),
    "SCSS": ("sass", "#df98bb"),
    "Sass": ("sass", "#df98bb"),
    "Objective-C": ("objectivec", "#a5b6c9"),
    "Go": ("go", "#66cfe1"),
    "PowerShell": ("powershell", "#85afe3"),
    "Dockerfile": ("docker", "#77b9ee"),
    "Rust": ("rust", "#e0a388"),
    "Vue": ("vuejs", "#6bd2a5"),
    "Lua": ("lua", "#93a4e8"),
    "Batchfile": ("batchfile", "#a9c9a0"),
}
FONT = "ui-monospace,DejaVu Sans Mono,Consolas,monospace"


def esc(s):
    return html.escape(str(s), quote=True)


def rgb(c):
    return tuple(bytes.fromhex(c.lstrip("#")))


def mix(a, b, t):
    return "#" + "".join(f"{round(x * (1 - t) + y * t):02x}" for x, y in zip(rgb(a), rgb(b)))


def defs():
    return (
        '<linearGradient id="panel" x2="1" y2="1" gradientUnits="objectBoundingBox">'
        '<stop stop-color="#18212a"/><stop offset=".66" stop-color="#131a21"/>'
        '<stop offset="1" stop-color="#152127"/></linearGradient>'
    )


def svg(w, h, title, body, definition=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
        f"<title>{esc(title)}</title><defs>{defs()}{definition}</defs>{body}</svg>"
    )


def txt(x, y, value, size=14, color=INK, anchor="start", weight=400, spacing=0):
    return (
        f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" text-anchor="{anchor}" font-family="{FONT}" '
        f'font-weight="{weight}" font-size="{size}" letter-spacing="{spacing}">{esc(value)}</text>'
    )


@lru_cache(maxsize=1)
def typeface():
    return TTFont(ART / "fonts/Silkscreen-Regular.ttf")


@lru_cache(maxsize=256)
def glyph(name):
    gs = typeface().getGlyphSet()
    pen = SVGPathPen(gs)
    gs[name].draw(pen)
    return pen.getCommands()


def pixel(x, y, word, size, color=INK, center=False):
    # Outline the display font. GitHub can serve these images without a font request.
    font = typeface()
    cmap = font.getBestCmap()
    scale = size / font["head"].unitsPerEm
    path = []
    cursor = 0
    for char in str(word):
        name = cmap.get(ord(char), ".notdef")
        if char != " ":
            path.append(f'<path transform="translate({cursor} 0)" d="{glyph(name)}"/>')
        cursor += font["hmtx"][name][0]
    if center:
        x -= cursor * scale / 2
    return f'<g fill="{color}" aria-label="{esc(word)}" transform="translate({x:.2f} {y:.2f}) scale({scale:.6f} {-scale:.6f})">{"".join(path)}</g>'


def box(x, y, w, h, fill, stroke="none", radius=0, sw=1):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def circle(x, y, r, fill, stroke="none", sw=1):
    return (
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
    )


def path(d, fill="none", extra=""):
    return f'<path d="{d}" fill="{fill}" {extra}/>'


def panel(w, h):
    return box(0.75, 0.75, w - 1.5, h - 1.5, "url(#panel)", LINE, 12, 1.5)


def data_uri(blob, kind):
    return "data:" + kind + ";base64," + base64.b64encode(blob).decode()


def inline_image(x, y, w, h, uri, extra=""):
    return f'<image x="{x}" y="{y}" width="{w}" height="{h}" xlink:href="{uri}" {extra}/>'


@lru_cache(maxsize=1)
def catalog():
    return json.loads((ART / "devicon-catalog.json").read_text(encoding="utf-8"))


def brand(name):
    if name in BRANDS:
        return BRANDS[name]
    slug = re.sub("[^a-z0-9]", "", name.casefold())
    if slug in catalog():
        return slug, catalog()[slug][1]
    raise ValueError(f"Add the official logo and color for {name!r} in art/logos and studio/graphics.py.")


def ensure_logos(names, offline):
    from .github_data import request

    for name in sorted(set(names)):
        slug, _ = brand(name)
        dest = ART / "logos" / (slug + ".svg")
        if dest.is_file():
            continue
        if offline or slug not in catalog():
            raise ValueError(f"Missing logo for {name}: {dest.name}")
        variant = catalog()[slug][0]
        data = request(
            f"https://cdn.jsdelivr.net/gh/devicons/devicon@v2.16.0/icons/{slug}/{slug}-{variant}.svg"
        )
        if b"<svg" not in data or len(data) > 500000:
            raise ValueError("Invalid upstream mark: " + name)
        dest.write_bytes(data)


@lru_cache(maxsize=64)
def logo_uri(name):
    slug, _ = brand(name)
    return data_uri((ART / "logos" / (slug + ".svg")).read_bytes(), "image/svg+xml")


def logo(name, x, y, size):
    return inline_image(x, y, size, size, logo_uri(name))


def wrap(value, width, lines):
    parts = textwrap.wrap(" ".join(str(value or "").split()), width=width, break_on_hyphens=False) or [""]
    if len(parts) > lines:
        parts = parts[: lines - 1] + [parts[lines - 1][: width - 1].rstrip() + "…"]
    return parts


def avatar_frame(uri, x, y, side):
    return inline_image(x, y, side, side, uri) + path(
        f"M{x - 4} {y + 8}v-12h12 M{x + side - 8} {y - 4}h12v12 M{x - 4} {y + side - 8}v12h12 M{x + side - 8} {y + side + 4}h12v-12",
        extra='stroke="#94afac" stroke-width="1.3"',
    )


def about(cfg, avatar, mobile=False):
    w, h = (400, 148) if mobile else (848, 151)
    ax, s = (310, 58) if mobile else (717, 92)
    x = 21 if mobile else 28
    head = pixel(x, 29, "> About", 14, TEAL) + txt(x, 65, cfg["display_name"], 32, INK, weight=700)
    head += txt(x + 80, 62, "@" + cfg["username"], 13, "#95b4ad")
    for i, line in enumerate(wrap(cfg["bio"], 35 if mobile else 70, 3)):
        head += txt(x, 93 + i * 19, line, 14 if mobile else 16, "#ccd8d9")
    return svg(
        w,
        h,
        "About " + cfg["display_name"],
        panel(w, h) + head + avatar_frame(avatar, ax, 33 if mobile else 30, s),
    )


def statistics(d, mobile=False):
    w, h = (400, 152) if mobile else (848, 94)
    vals = [
        (sum(d["days"].values()), "Contributions"),
        (len(d["repos"]), "Repositories"),
        (sum(r["stargazers_count"] for r in d["repos"]), "Stars"),
        (d["followers"], "Followers"),
    ]
    out = panel(w, h)
    cols = 2 if mobile else 4
    cell = w / cols
    for i, (n, label) in enumerate(vals):
        c = i % cols
        row = i // cols
        x = cell * c + 22
        y = 76 * row
        if c:
            out += path(f"M{cell * c} {y + 18}v{42 if mobile else 58}", extra='stroke="#304046"')
        if mobile and i == 2:
            out += path("M16 76H384", extra='stroke="#304046"')
        out += pixel(x, y + (38 if mobile else 45), str(n), 31 if mobile else 35, "#e5f1ee")
        out += txt(x, y + (60 if mobile else 71), label.upper(), 11 if mobile else 12, MUTE, spacing=1)
    return svg(w, h, "Public GitHub statistics", out)


def identicon(name, c, at_x=0, at_y=0, size=76):
    seed = hashlib.sha256(name.casefold().encode()).digest()
    step = size / 16
    bg = mix("#0c1218", c, 0.14)
    s = box(at_x, at_y, size, size, bg, mix(bg, c, 0.22), 6)
    blocks = []
    for y in range(10):
        for x in range(5):
            k = y * 5 + x
            b = seed[k % 32] ^ seed[(k * 3 + 7) % 32]
            if (b % 11) < 5:
                continue
            shade = mix(c, "#fff8d8", 0.26) if b % 5 == 0 else (c if b % 3 else mix(c, bg, 0.35))
            for col in (x, 9 - x):
                blocks.append(
                    box(
                        round(at_x + (3 + col) * step, 2),
                        round(at_y + (3 + y) * step, 2),
                        round(step + 0.04, 2),
                        round(step + 0.04, 2),
                        shade,
                    )
                )
    return s + '<g shape-rendering="crispEdges">' + "".join(blocks) + "</g>"


def description(cfg, r):
    return (
        r.get("description")
        or cfg["descriptions_if_empty"].get(r["full_name"])
        or r.get("readme_summary")
        or f"{r['name']} is a public {r['language'] + ' ' if r['language'] else ''}project by {r['full_name'].split('/')[0]}."
    )


def project(cfg, r):
    w, h = 400, 143
    lang = r["language"]
    col = brand(lang)[1] if lang else "#9bb2ae"
    title = r["name"]
    bio = description(cfg, r)
    lines = wrap(bio, 33, 2)
    title_lines = wrap(title, 26, 2)
    t = panel(w, h) + identicon(r["full_name"], col, 16, 19, 76)
    for i, line in enumerate(title_lines):
        t += txt(106, 37 + i * 16, line, 15, INK, weight=700)
    base = 63 if len(title_lines) == 1 else 74
    for i, line in enumerate(lines):
        t += txt(106, base + 17 * i, line, 12, "#b7c6c6")
    t += path("M16 104H384", extra='stroke="#2a393f"') + path(
        "M19 113l2.1 4.3 4.7.7-3.4 3.3.8 4.7-4.2-2.2-4.2 2.2.8-4.7-3.4-3.3 4.7-.7z", fill="#87c69a"
    )
    t += txt(34, 125, str(r["stargazers_count"]), 12, "#b3d8b9")
    if lang:
        start = w - 16 - (len(lang) * 7.5 + 22)
        t += logo(lang, start, 112, 16) + txt(w - 16, 125, lang, 12, "#d0d9d8", "end")
    return svg(w, h, r["full_name"], t)
