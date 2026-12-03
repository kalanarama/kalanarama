"""Offline checks for a generated profile. Run with python -m unittest discover -s tests."""

import copy
import json
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio import arsenal, github_data, graphics, profile, solar
from studio.hero import FPS, FRAMES, HEIGHT, SECONDS, WIDTH, Studio, timings
from studio.orbit_layout import plan_layout, swept_overlaps


class PublicProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        cls.data = json.loads((ROOT / "data/public.json").read_text(encoding="utf-8"))
        cls.readme = (ROOT / "README.md").read_text(encoding="utf-8")

    def test_readme_and_asset_paths(self):
        variants = [profile.readme(self.config, self.data, published=value) for value in (True, False)]
        self.assertIn(self.readme, variants)
        asset_root = profile.live_assets_url(self.config)
        for path in re.findall('(?:src|srcset)="([^"]+)"', self.readme):
            relative = "assets/" + path.removeprefix(asset_root) if path.startswith(asset_root) else path
            self.assertTrue(relative.startswith("assets/") and (ROOT / relative).is_file(), path)
        groups = profile.layout(self.config, self.data)
        for i, (_, _, _, body) in enumerate(groups):
            self.assertEqual(body.count('src="assets/divider.svg"'), int(i < len(groups) - 1))
        for project in profile.prepare_projects(self.config, self.data):
            self.assertIn(f'href="{project["html_url"]}"', self.readme)

    def test_manual_arsenal(self):
        expected = [name for row in arsenal.rows(self.config) for name in row]
        tree = ET.parse(ROOT / "assets/arsenal.svg")
        ns = {"s": "http://www.w3.org/2000/svg"}
        self.assertEqual(len(tree.findall("s:image", ns)), len(expected))
        self.assertIn(arsenal.FOCUS, self.readme)
        with tempfile.TemporaryDirectory() as tmp:
            cfg = copy.deepcopy(self.config)
            cfg["technology"] = [["Java", "Git"], ["GitHub"]]
            cfg["badges"] = [{"label": "Java", "color": "#ffffff"}]
            self.assertIn("Java, Git / GitHub", profile.arsenal_markup(cfg))
            _, result = arsenal.logos(cfg)
            target = Path(tmp) / "logos.svg"
            target.write_text(result, encoding="utf-8")
            self.assertEqual(len(ET.parse(target).findall("s:image", ns)), 3)
            self.assertIn('fill="#000000"', arsenal.badge_spec(cfg["badges"][0])[2])
        self.assertEqual(arsenal.rows({"technology": ["Java", "Git"]}), [["Java", "Git"]])

    def test_shared_config_edits(self):
        tech = self.config["technology"]
        if not tech:
            self.skipTest("This profile has an empty stack")
        sample = copy.deepcopy(tech[:5])
        sample.reverse()
        new_item = {"name": "Sample Tool", "icon": sample[0]["icon"], "color": "#abcded", "orbit": 2}
        sample.append(new_item)
        sample.pop(1)
        cfg = dict(self.config, technology=sample)
        rows = [name for row in arsenal.rows(cfg) for name in row]
        self.assertEqual(rows, [item["name"] for item in sample])
        avatar = graphics.data_uri((ROOT / "data/avatar.png").read_bytes(), "image/png")
        for mobile in (True, False):
            tree = ET.fromstring(solar.render(cfg, self.data, avatar, mobile, False))
            self.assertEqual(
                [node.get("data-name") for node in tree.findall(".//*[@data-role='planet']")], rows
            )
            self.assertEqual(
                [node.get("aria-label") for node in tree.findall(".//*[@data-role='label']")], rows
            )
        with self.assertRaises(ValueError):
            arsenal.entries(dict(cfg, technology=sample + [sample[0]]))
        self.assertFalse(solar.repository_moons(sample, {"repos": [], "repo_bytes": {}}))

    def test_planets_meteors_and_moons(self):
        names = [i["name"] for i in arsenal.entries(self.config)]
        moons = solar.repository_moons(arsenal.entries(self.config), self.data)
        for suffix in ("", "-mobile"):
            for end in ("", "-still"):
                root = ET.parse(ROOT / "assets" / f"solar{suffix}{end}.svg")
                planets = root.findall(".//*[@data-role='planet']")
                self.assertEqual([p.get("data-name") for p in planets], names)
                self.assertEqual(
                    [p.get("aria-label") for p in root.findall(".//*[@data-role='label']")], names
                )
                for planet in planets:
                    self.assertIsNone(planet.get("opacity"))
                    self.assertFalse(any(n.get("attributeName") == "opacity" for n in planet.iter()))
                meteors = root.findall(".//*[@data-role='meteor']")
                self.assertTrue(all(not "".join(m.itertext()).strip() for m in meteors))
                self.assertEqual(bool(meteors), bool(self.data["pushes"]))
                satellites = ["".join(m.itertext()) for m in root.findall(".//*[@data-role='moon']")]
                self.assertCountEqual(satellites, moons.values())
                labels = "".join(root.getroot().itertext())
                self.assertNotIn("%", labels)
                self.assertIn("planets = technologies · meteors = activity", labels)
                self.assertEqual("moons = repositories" in labels, bool(moons))
                self.assertEqual(
                    any("animate" in n.tag for n in root.iter()), not end and bool(names or meteors)
                )

    def test_orbits_clear_between_frames(self):
        tech = arsenal.entries(self.config)
        for mobile in (True, False):
            p = plan_layout(tech, mobile)
            obstacles = np.concatenate(
                (p.planets, np.tile([[p.center]], (len(p.planets), 1, 1))), axis=1
            )
            radii = np.r_[p.occupied, p.avatar_radius + 3]
            extents = np.repeat(radii[:, None], 2, axis=1)
            for i in range(len(tech)):
                self.assertFalse(
                    swept_overlaps(p.labels[:, i], p.sizes[i] / 2, obstacles, extents).any()
                )
                if i:
                    self.assertFalse(
                        swept_overlaps(
                            p.labels[:, i], p.sizes[i] / 2, p.labels[:, :i], p.sizes[:i] / 2
                        ).any()
                    )
                relative = p.planets[:, i, None, :] - obstacles[:, i + 1 :]
                step = np.roll(relative, -1, axis=0) - relative
                time = np.clip(-(relative * step).sum(2) / np.maximum((step * step).sum(2), 1e-12), 0, 1)
                closest = np.linalg.norm(relative + step * time[:, :, None], axis=2)
                self.assertTrue((closest > radii[i] + radii[i + 1 :]).all())
                self.assertTrue((p.labels[:, i] - p.sizes[i] / 2 >= [0, 36]).all())
                self.assertTrue((p.labels[:, i] + p.sizes[i] / 2 <= [p.width, p.height - 25]).all())

    def test_public_snapshot(self):
        self.assertEqual(self.config["username"], self.data["username"])
        end = date.fromisoformat(self.data["as_of"])
        self.assertEqual(
            set(self.data["days"]),
            {(end - timedelta(days=d)).isoformat() for d in range(365)},
        )
        self.assertTrue(all(isinstance(v, int) and v >= 0 for v in self.data["days"].values()))
        pool = {r["full_name"] for r in self.data["repos"] + self.data["projects"]}
        for c in self.data["commits"]:
            self.assertIn(c["repo"], pool)
            self.assertRegex(c["sha"], "^[0-9a-f]{40}$")
        with self.assertRaises(ValueError):
            github_data.repo_summary({"private": True})
        with self.assertRaises(ValueError):
            github_data.repo_summary({"visibility": "internal"})

    def test_project_icon(self):
        a = "owner/example"
        b = "someone-else/example"
        self.assertEqual(graphics.identicon(a, "#abcdef"), graphics.identicon(a.upper(), "#abcdef"))
        self.assertNotEqual(graphics.identicon(a, "#abcdef"), graphics.identicon(b, "#abcdef"))

    def test_motion_assets(self):
        scene = Studio(self.data["commits"])
        mask = scene.room.hand_guard >= 0.9999
        self.assertGreater(mask.sum(), 15000)
        self.assertTrue(np.array_equal(np.asarray(scene.frame(0)), np.asarray(scene.frame(FRAMES))))
        self.assertEqual(FRAMES, FPS * SECONDS)
        for name in ("hero.gif", "hero.webp"):
            with Image.open(ROOT / "assets" / name) as im:
                self.assertEqual(im.size, (WIDTH, HEIGHT))
                self.assertEqual(im.n_frames, FRAMES)
                self.assertEqual(im.info["loop"], 0)
                duration = 0
                lamp_levels = []
                for i in range(im.n_frames):
                    im.seek(i)
                    im.load()
                    duration += im.info["duration"]
                    colors = np.asarray(im.convert("RGB"))[mask]
                    if i == 0:
                        hand = colors.copy()
                        if name.endswith("webp"):
                            self.assertTrue(np.array_equal(hand, scene.master[mask]))
                    self.assertTrue(np.array_equal(colors, hand), (name, i))
                    lamp = im.crop((618, 111, 708, 149)).convert("RGB")
                    lamp_levels.append(sum(ImageStat.Stat(lamp).mean) / 3)
                self.assertEqual(duration, SECONDS * 1000)
                self.assertEqual(duration, sum(timings(100 if name.endswith("gif") else 1000)))
                self.assertGreater(max(lamp_levels) - min(lamp_levels), 2.5, name)
        for suffix in ("", "-mobile"):
            moving = (ROOT / "assets" / f"divider{suffix}.svg").read_text()
            still = (ROOT / "assets" / f"divider{suffix}-still.svg").read_text()
            self.assertIn("<animateTransform", moving)
            self.assertNotIn("<animate", still)


if __name__ == "__main__":
    unittest.main()
