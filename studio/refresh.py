"""Incremental V4 refresh, against the last published sun-assets checkout."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from functools import lru_cache
from http.client import IncompleteRead
from io import BytesIO
from pathlib import Path
from urllib.error import URLError

from PIL import Image

from . import arsenal, github_data, graphics, profile, solar
from .http_cache import ConditionalReads, DeferredRefresh

ROOT = Path(__file__).resolve().parents[1]
HERO = ("hero.webp", "hero.gif", "hero-still.png")
SIX_HOURS = 6 * 60 * 60
STATE = "data/render-state.json"


def digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


@lru_cache(maxsize=512)
def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def put(path, content):
    if path.is_file() and path.read_bytes() == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return True


def signatures(root, cfg, d, avatar):
    """Fingerprint the values the V4 renderers actually display, per output file."""
    def code(name):
        return file_hash(root / "studio" / (name + ".py"))

    def art(name):
        return file_hash(root / "art" / name)

    def tile(ref):
        path = arsenal.icon_location(ref)[2].relative_to(graphics.ART)
        return art(path)

    tools = arsenal.entries(cfg)
    icons = {t["icon"]: tile(t["icon"]) for t in tools}
    base = (code("graphics"), art("fonts/Silkscreen-Regular.ttf"))
    photo = hashlib.sha256(avatar).hexdigest()
    days = d["days"]
    totals = (sum(days.values()), len(d["repos"]), sum(r["stargazers_count"] for r in d["repos"]), d["followers"])
    projects = profile.prepare_projects(cfg, d)
    all_keys = {}

    def variants(name, values, moving=False):
        key = digest((base, values))
        for size in ("", "-mobile"):
            for still in (("", "-still") if moving else ("",)):
                all_keys[name + size + still + ".svg"] = key

    variants("about", (cfg["username"], cfg["display_name"], cfg["bio"], photo))
    variants("stats", totals)
    variants("city", (code("scenes"), d["username"], days))
    variants("arcade", (code("scenes"), days), moving=True)
    variants("divider", code("arsenal"), moving=True)
    moon_map = solar.repository_moons(tools, d)
    meteor_count = min(3, len({p["at"] for p in d["pushes"] if p.get("at")}))
    variants("solar", (code("solar"), code("orbit_layout"), code("scenes"), code("arsenal"),
                       d["username"], photo, [(t["name"], t["color"], t["orbit"], t["icon"]) for t in tools],
                       icons, moon_map, meteor_count), moving=True)
    rows = [[(item["name"], item["icon"]) for item in row] for row in arsenal.configured_rows(cfg)]
    all_keys["arsenal.svg"] = digest((base, code("arsenal"), rows, icons))
    for i, badge in enumerate(arsenal.badges(cfg), 1):
        all_keys[f"badge-{i}.svg"] = digest((base, code("arsenal"), badge))
    for i, repo in enumerate(projects, 1):
        lang = repo["language"]
        logo = art("logos/" + graphics.brand(lang)[0] + ".svg") if lang else None
        all_keys[f"project-{i}.svg"] = digest((base, art("devicon-catalog.json") if lang else None,
            repo["full_name"], repo["name"], graphics.description(cfg, repo), lang, logo, repo["stargazers_count"]))
    pages = digest((code("profile"), cfg, totals, (min(days), max(days)),
                    max(days.values()), sum(n > 0 for n in days.values()),
                    [(r["html_url"], r["full_name"], r["language"], r["stargazers_count"],
                      graphics.description(cfg, r)) for r in projects]))
    return {"vectors": all_keys, "pages": pages}


def hero_inputs(root, commits):
    design = digest([file_hash(root / name) for name in
                     ("studio/hero.py", "studio/ambient.py", "art/studio.webp", "art/fonts/Silkscreen-Regular.ttf")])
    terminal = digest([(c["sha"][:7], c["repo"].split("/")[-1][:27], c["message"][:42]) for c in commits])
    return {"design": design, "terminal": terminal}


def hero_due(last, wanted, assets, now):
    if any(not (assets / name).is_file() for name in HERO) or last["design"] != wanted["design"]:
        return True
    return last["terminal"] != wanted["terminal"] and now - last["rendered_at"] >= SIX_HOURS


def last_state(output, cache_dir, head, data, avatar):
    memo = cache_dir / "render-state.json"
    if memo.is_file():
        try:
            cached = read_json(memo)
            if cached["head"] == head:
                return cached["state"]
        except (OSError, KeyError, ValueError):
            pass
    if (output / STATE).is_file():
        return read_json(output / STATE)
    # Legacy V4 rendered its hero together with this snapshot every time it published.
    timestamp = subprocess.check_output(["git", "-C", str(output), "show", "-s", "--format=%ct", "HEAD"], text=True)
    old_cfg = read_json(output / "config.json")
    return {**signatures(output, old_cfg, data, avatar),
            "hero": {**hero_inputs(output, data["commits"]), "rendered_at": int(timestamp)}}


def save_state(output, cache_dir, head, state, payload_changed):
    if payload_changed:
        put(output / STATE, json_bytes(state))
        return False
    # A renderer edit can produce identical pixels. Remember it without a public metadata-only commit.
    return put(cache_dir / "render-state.json", json_bytes({"head": head, "state": state}))


def refresh_data(output, cfg, previous, current, old_avatar, avatar, last, now):
    assets = output / "assets"
    if old_avatar != avatar:
        with Image.open(BytesIO(old_avatar)) as a, Image.open(BytesIO(avatar)) as b:
            if a.size == b.size and a.convert("RGB").tobytes() == b.convert("RGB").tobytes():
                avatar = old_avatar
    arsenal.ensure_icons(cfg, offline=False)
    graphics.ensure_logos([r["language"] for r in profile.prepare_projects(cfg, current) if r["language"]], offline=False)
    target = signatures(ROOT, cfg, current, avatar)
    before, after = last["vectors"], target["vectors"]
    selected = {name for name, key in after.items() if before.get(name) != key or not (assets / name).is_file()}
    obsolete = before.keys() - after.keys()
    pages_due = target["pages"] != last["pages"] or any(
        not (output / name).is_file() for name in ("README.md", "preview/index.html"))
    changed = False
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        if selected:
            profile.render_vectors(cfg, current, avatar, stage, only=selected)
        if pages_due:
            changed |= put(output / "README.md", profile.readme(cfg, current).encode())
            changed |= put(output / "preview/index.html", profile.preview(cfg, current, assets).encode())
        for name in sorted(selected):
            changed |= put(assets / name, (stage / name).read_bytes())
    for name in obsolete:
        if (assets / name).is_file():
            (assets / name).unlink()
            changed = True
    if current != previous:
        changed |= put(output / "data/public.json", json_bytes(current))
    if avatar != old_avatar:
        changed |= put(output / "data/avatar.png", avatar)
    wanted = hero_inputs(ROOT, current["commits"])
    due = hero_due(last["hero"], wanted, assets, now)
    print("Vector renders:", ", ".join(sorted(selected)) or "none", "| public data changed:", current != previous)
    print("Hero:", "ready for separate render" if due else "kept")
    return {**target, "hero": last["hero"]}, changed, due


def refresh_hero(output, last, data, now):
    assets = output / "assets"
    wanted = hero_inputs(ROOT, data["commits"])
    if not hero_due(last["hero"], wanted, assets, now):
        return last, False
    from . import hero  # Only the heavy process needs OpenCV or opens the master image.
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        hero.render(data["commits"], stage)
        changed = [put(assets / name, (stage / name).read_bytes()) for name in HERO]
    return {**last, "hero": {**wanted, "rendered_at": int(now)}}, any(changed)


def actions_output(name, value):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            print(f"{name}={str(value).lower()}", file=f)


def run(mode, output, cache_dir):
    head = subprocess.check_output(["git", "-C", str(output), "rev-parse", "HEAD"], text=True).strip()
    cfg, previous = read_json(ROOT / "config.json"), read_json(output / "data/public.json")
    old_avatar = (output / "data/avatar.png").read_bytes()
    last = last_state(output, cache_dir, head, previous, old_avatar)
    now = time.time()
    if mode == "hero":
        state, changed = refresh_hero(output, last, previous, now)
        actions_output("cache_changed", save_state(output, cache_dir, head, state, changed))
        return
    http = ConditionalReads(cache_dir, os.environ.get("SUN_READ_TOKEN", ""))
    complete = False
    try:
        current, avatar = github_data.fetch(cfg, client=http)
        complete = True
    except (DeferredRefresh, URLError, TimeoutError, IncompleteRead, json.JSONDecodeError) as exc:
        # No output files or Git refs have been touched; the next tick retries the complete snapshot.
        print("::warning::Public data refresh deferred. Last published snapshot retained.", str(exc))
        actions_output("hero_due", False)
        return
    finally:
        dirty_http = http.save(complete)
        actions_output("http_changed", dirty_http)
        print(f"GitHub reads: {http.requests}; conditional cache hits: {http.hits}")
    state, changed, due = refresh_data(output, cfg, previous, current, old_avatar, avatar, last, now)
    dirty_state = save_state(output, cache_dir, head, state, changed)
    actions_output("cache_changed", dirty_state)
    actions_output("hero_due", due)
    actions_output("collected", True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("data", "hero"))
    parser.add_argument("output", type=Path)
    parser.add_argument("cache_dir", type=Path)
    args = parser.parse_args()
    run(args.mode, args.output, args.cache_dir)
