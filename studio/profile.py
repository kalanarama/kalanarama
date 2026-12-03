import html
import mimetypes
import re
from urllib.parse import urlparse

from . import arsenal, scenes, solar
from . import graphics as g


def picture(asset, alt, width=848, mobile=None, still=None, mobile_still=None, webp=None):
    esc = g.esc
    choices = []
    if mobile_still:
        choices.append(("(max-width: 600px) and (prefers-reduced-motion: reduce)", mobile_still))
    if still:
        choices.append(("(prefers-reduced-motion: reduce)", still))
    if mobile:
        choices.append(("(max-width: 600px)", mobile))
    image = f'<img src="assets/{asset}" width="{width}" alt="{esc(alt)}">'
    if not choices and not webp:
        return image
    return (
        "<picture>"
        + "".join(f'<source media="{media}" srcset="assets/{file}">' for media, file in choices)
        + (f'<source type="image/webp" srcset="assets/{webp}">' if webp else "")
        + image
        + "</picture>"
    )


def group(items, align="left"):
    return f'<p align="{align}">' + "\n".join(items) + "</p>"


def arsenal_markup(cfg):
    groups = arsenal.rows(cfg)
    blocks = []
    if groups:
        width = max(map(len, groups)) * (arsenal.SIDE + arsenal.GAP) - arsenal.GAP
        alt = " / ".join(", ".join(row) for row in groups)
        blocks.append(group([picture("arsenal.svg", alt, width)], "center"))
    blocks.append(group(["<strong>" + g.esc(arsenal.FOCUS) + "</strong>"], "center"))
    badges = []
    for i, spec in enumerate(arsenal.badges(cfg), 1):
        label, width, _ = arsenal.badge_spec(spec)
        badges.append(picture(f"badge-{i}.svg", label, width))
    if badges:
        blocks.append(group(badges, "center"))
    return "\n\n".join(blocks)


def link(url, inner):
    if urlparse(url).scheme not in ("https", "mailto"):
        raise ValueError("Expected an HTTPS or email contact")
    return f'<a href="{g.esc(url)}">{inner}</a>'


def prepare_projects(cfg, d):
    if cfg["featured_mode"] == "manual":
        catalog = {r["full_name"].casefold(): r for r in d["repos"] + d["projects"]}
        keys = list(dict.fromkeys(cfg["featured"]))[: int(cfg["featured_limit"])]
        try:
            return [catalog[name.casefold()] for name in keys]
        except KeyError as exc:
            raise ValueError("Fetch live data for the newly selected repository: " + str(exc)) from exc
    return d["projects"][: int(cfg["featured_limit"])]


def layout(cfg, d, *, live=False):
    login = cfg["username"]
    dates = sorted(d["days"])
    stars = sum(r["stargazers_count"] for r in d["repos"])
    total = sum(d["days"].values())
    active = sum(n > 0 for n in d["days"].values())
    peak = max(d["days"].values())
    projects = prepare_projects(cfg, d)
    groups = [
        (
            "studio",
            "Studio",
            "",
            group(
                [
                    picture(
                        "hero.gif",
                        "Night coding studio. A woman rests her chin on her hand beside a sleeping cat. Public commits scroll inside the CRT while the room lights breathe.",
                        still="hero-still.png",
                        webp="hero.webp",
                    )
                ]
            ),
        ),
        (
            "about",
            "About",
            "",
            group(
                [
                    picture(
                        "about.svg",
                        f"{cfg['display_name']}, @{login}. {cfg['bio']}",
                        mobile="about-mobile.svg",
                    )
                ]
            ),
        ),
        (
            "statistics",
            "Statistics",
            "",
            group(
                [
                    picture(
                        "stats.svg",
                        (
                            f"Public GitHub statistics for @{login}, including contributions, repositories, stars and followers."
                            if live
                            else f"{total} contributions, {len(d['repos'])} public repositories, {stars} stars, {d['followers']} followers."
                        ),
                        mobile="stats-mobile.svg",
                    )
                ]
            ),
        ),
        (
            "arsenal",
            "Arsenal",
            "Tech Arsenal",
            arsenal_markup(cfg),
        ),
    ]
    rows = []
    for i in range(0, len(projects), 2):
        cards = []
        for j, r in enumerate(projects[i : i + 2], i):
            desc = g.description(cfg, r)
            alt = f"{r['full_name']} — {desc} · {r['language'] or 'Language unlisted'} · {r['stargazers_count']} stars"
            if live:
                alt = f"{r['full_name']} on GitHub. Current project description, language and stars."
            cards.append(link(r["html_url"], picture(f"project-{j + 1}.svg", alt, 400)))
        rows.append(group(cards))
    groups.append(("projects", "Projects", "Featured Projects", "\n\n".join(rows)))
    groups.append(
        (
            "solar",
            "Solar System",
            "",
            group(
                [
                    picture(
                        "solar.svg",
                        f"Solar System. {len(arsenal.entries(cfg))} technology planets orbit the GitHub avatar. "
                        + ", ".join(t["name"] for t in arsenal.entries(cfg))
                        + ". Shooting stars follow recent public activity.",
                        mobile="solar-mobile.svg",
                        still="solar-still.svg",
                        mobile_still="solar-mobile-still.svg",
                    )
                ]
            ),
        )
    )
    groups.append(
        (
            "city",
            "City",
            "The city I built this year",
            group(
                [
                    picture(
                        "city.svg",
                        (
                            "Daily contribution city for the last 365 days of public GitHub activity."
                            if live
                            else f"Daily contribution city, {dates[0]} to {dates[-1]}. {total} contributions, {active} active days, busiest day {peak}."
                        ),
                        mobile="city-mobile.svg",
                    )
                ]
            ),
        )
    )
    groups.append(
        (
            "arcade",
            "Arcade",
            "Contribution Arcade",
            group(
                [
                    picture(
                        "arcade.svg",
                        f"Animated space shooter over the same {len(dates)} days of GitHub activity.",
                        mobile="arcade-mobile.svg",
                        still="arcade-still.svg",
                        mobile_still="arcade-mobile-still.svg",
                    )
                ]
            ),
        )
    )
    groups.append(
        (
            "contact",
            "Contact",
            "Contact",
            group(
                [
                    " · ".join(
                        link(
                            url,
                            g.esc(label) + (" · @" + g.esc(login) if label == "GitHub" else ""),
                        )
                        for label, url in cfg["contacts"].items()
                    )
                ]
            ),
        )
    )
    rule = group(
        [
            picture(
                "divider.svg",
                "",
                mobile="divider-mobile.svg",
                still="divider-still.svg",
                mobile_still="divider-mobile-still.svg",
            )
        ],
        "center",
    )
    return [
        (slug, nav, head, body + ("\n\n" + rule if i < len(groups) - 1 else ""))
        for i, (slug, nav, head, body) in enumerate(groups)
    ]


def live_assets_url(cfg):
    login = cfg["username"]
    return f"https://raw.githubusercontent.com/{login}/{login}/sun-assets/assets/"


def readme(cfg, d, *, published=False):
    sections = layout(cfg, d, live=published)
    markup = (
        "<!-- Generated by generate.py. Edit config.json to customize. -->\n\n"
        + "\n\n".join(("## " + title + "\n\n" if title else "") + body for _, _, title, body in sections)
        + "\n"
    )
    if published:
        asset_url = live_assets_url(cfg)
        markup = re.sub(r'((?:src|srcset)=")assets/', lambda match: match[1] + asset_url, markup)
    return markup


def render_vectors(cfg, d, avatar, dest, only=None):
    uri = g.data_uri(avatar, "image/png")

    def put(name, render, *args):
        if only is None or name in only:
            (dest / name).write_text(render(*args) + "\n", encoding="utf-8")

    for mobile in (False, True):
        variant = "-mobile" if mobile else ""
        put("about" + variant + ".svg", g.about, cfg, uri, mobile)
        put("stats" + variant + ".svg", g.statistics, d, mobile)
        put("city" + variant + ".svg", scenes.city, d, mobile)
        for motion in (True, False):
            suffix = variant + ("" if motion else "-still") + ".svg"
            put("solar" + suffix, solar.render, cfg, d, uri, mobile, motion)
            put("arcade" + suffix, scenes.arcade, d, mobile, motion)
            put("divider" + suffix, arsenal.divider, mobile, motion)
    put("arsenal.svg", lambda: arsenal.logos(cfg)[1])
    for i, spec in enumerate(arsenal.badges(cfg), 1):
        put(f"badge-{i}.svg", lambda item: arsenal.badge_spec(item)[2], spec)
    for j, r in enumerate(prepare_projects(cfg, d), 1):
        put(f"project-{j}.svg", g.project, cfg, r)


def preview(cfg, d, asset_dir, standalone=False):
    sections = layout(cfg, d)
    nav = "".join(f'<a href="#{slug}">{name}</a>' for slug, name, _, _ in sections)
    chunks = []
    for slug, _, head, body in sections:
        title = f"<h2>{html.escape(head)}</h2>" if head else ""
        chunks.append(f'<section id="{slug}">' + title + body + "</section>")
    markup = "".join(chunks)

    def embedded(match):
        name = match[1]
        if not standalone:
            return '"../assets/' + name + '"'
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        return '"' + g.data_uri((asset_dir / name).read_bytes(), mime) + '"'

    markup = re.sub(r'"assets/([A-Za-z0-9._-]+)"', embedded, markup)
    style = """
    *{box-sizing:border-box}html{color-scheme:dark;scroll-behavior:smooth;background:#0d1117}
    body{margin:0;color:#e6edf3;font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
    main,nav{width:min(848px,calc(100% - 48px));margin:auto}main{padding:22px 0 44px}
    nav{display:flex;gap:8px 16px;flex-wrap:wrap;padding:15px 0 11px;border-bottom:1px solid #28313b}
    nav a{font-size:12px;color:#a6bbb8;text-decoration:none}a{color:#70b8fa}
    nav a:hover,a:hover{text-decoration:underline}img{max-width:100%;height:auto;vertical-align:top}
    p{margin:0 0 14px}picture{display:inline}section{scroll-margin-top:15px}
    h2{font-size:23px;line-height:1.35;letter-spacing:-.3px;font-weight:600;border-bottom:1px solid #30363d;padding-bottom:7px;margin:26px 0 14px}
    #arsenal p:first-of-type{margin:0 0 24px}#arsenal strong{font-size:15px}#arsenal p{line-height:1.65}
    #projects p{line-height:1.8}#projects img{margin-bottom:5px}
    @media(max-width:600px){main,nav{width:calc(100% - 24px)}main{padding-top:14px}h2{font-size:21px}nav{gap:4px 11px}#arsenal strong{font-size:14px}#projects a{display:inline-block;width:min(100%,400px)}}
    @media(prefers-color-scheme:light){html{color-scheme:light;background:#fff}body{color:#1f2328}nav,h2{border-color:#d1d9e0}nav a{color:#53626e}a{color:#0969da}}
    @media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
    """
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>sun · @"
        + html.escape(cfg["username"])
        + " · Profile preview</title><style>"
        + style
        + '</style><nav aria-label="Preview sections">'
        + nav
        + "</nav><main>"
        + markup
        + "</main></html>"
    )
