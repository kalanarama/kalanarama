"""Build the README and its images. Run from any directory; see INSTALL.md."""

import argparse
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from studio import arsenal, github_data, graphics, hero, profile

ROOT = Path(__file__).resolve().parent


@contextmanager
def build_lock():
    # A stale process cannot strand the lock: the OS releases the file lock on exit.
    with (ROOT / ".profile-build.lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            f.seek(0, 2)
            if f.tell() == 0:
                f.write(b" ")
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def publish(stage, items):
    saved = []
    installed = []
    with tempfile.TemporaryDirectory(dir=ROOT) as backup:
        try:
            for name in items:
                old = ROOT / name
                if old.exists():
                    os.replace(old, Path(backup) / name)
                    saved.append(name)
                os.replace(stage / name, old)
                installed.append(name)
        except BaseException:
            for name in reversed(installed):
                os.replace(ROOT / name, stage / name)
            for name in reversed(saved):
                os.replace(Path(backup) / name, ROOT / name)
            raise


def build(args):
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if not 0 <= cfg["featured_limit"] <= 24:
        raise ValueError("featured_limit must be 0–24")
    if cfg["featured_mode"] not in ("pinned", "manual"):
        raise ValueError("Choose pinned or manual")
    with build_lock(), tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp)
        dest = stage / "assets"
        dest.mkdir()
        if args.offline:
            d = json.loads((ROOT / "data/public.json").read_text(encoding="utf-8"))
            avatar = (ROOT / "data/avatar.png").read_bytes()
            if cfg["username"].casefold() != d["username"].casefold():
                raise ValueError("Run a live refresh for the new username")
        else:
            token = ""
            if args.actions_auth:
                if os.environ.get("GITHUB_ACTIONS") != "true":
                    raise ValueError("--actions-auth is for the installed Actions workflow")
                token = os.environ["SUN_READ_TOKEN"]
            d, avatar = github_data.fetch(cfg, token=token)
        chosen = profile.prepare_projects(cfg, d)
        names = {r["language"] for r in chosen if r["language"]}
        arsenal.ensure_icons(cfg, args.offline)
        graphics.ensure_logos(names, args.offline)
        profile.render_vectors(cfg, d, avatar, dest)
        hero.render(d["commits"], dest)
        (stage / "README.md").write_text(
            profile.readme(cfg, d, published=not args.actions_auth), encoding="utf-8"
        )
        (stage / "data").mkdir()
        (stage / "data/public.json").write_text(
            json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (stage / "data/avatar.png").write_bytes(avatar)
        (stage / "preview").mkdir()
        (stage / "preview/index.html").write_text(profile.preview(cfg, d, dest), encoding="utf-8")
        publish(stage, ["assets", "data", "README.md", "preview"])
        print(f"Built {cfg['username']} using {len(d['days'])} verified dates through {d['as_of']}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline", action="store_true", help="Render the bundled real snapshot without fetching"
    )
    mode.add_argument(
        "--actions-auth",
        action="store_true",
        help="Use the token explicitly provided by the installed workflow",
    )
    build(parser.parse_args())
