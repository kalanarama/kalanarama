import copy
import gzip
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from PIL import Image

from studio import github_data, profile, refresh
from studio.http_cache import ConditionalReads, DeferredRefresh


class CachedReadsTests(unittest.TestCase):
    url = "https://api.github.com/users/example"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)

    def reader(self, opener, now=1000):
        return ConditionalReads(self.cache, "test-only", opener=opener, clock=lambda: now, sleep=lambda _: None)

    def response(self, body, headers=None):
        result = io.BytesIO(body)
        result.headers = headers or {}
        return result

    def test_not_modified_reuses_verified_transformed_response(self):
        decode = Mock(return_value=b"thumbnail")
        first = self.reader(Mock(return_value=self.response(b"original", {"ETag": '"v1"'})))
        self.assertEqual(first.get(self.url, transform=decode), b"thumbnail")
        self.assertTrue(first.save(True))
        revalidate = Mock(side_effect=HTTPError(self.url, 304, "Not Modified", {}, None))
        second = self.reader(revalidate)
        self.assertEqual(second.get(self.url, transform=decode), b"thumbnail")
        request = revalidate.call_args.args[0]
        self.assertEqual(request.get_header("If-none-match"), '"v1"')
        self.assertEqual(second.hits, 1)
        self.assertFalse(second.save(True))
        self.assertNotIn(b"test-only", gzip.decompress(first.path.read_bytes()))
        decode.assert_called_once()

    def test_limit_persists_across_runners_without_installing_partial_responses(self):
        seed = self.reader(Mock(return_value=self.response(b"good", {"ETag": '"good"'})))
        seed.get(self.url)
        seed.save(True)
        limited = HTTPError(self.url, 403, "Forbidden", {"X-RateLimit-Remaining": "0",
                            "X-RateLimit-Reset": "2000", "Retry-After": "120"}, io.BytesIO())
        partial = self.reader(Mock(side_effect=[self.response(b"incomplete", {"ETag": '"bad"'}), limited]))
        partial.get(self.url)
        with self.assertRaises(DeferredRefresh):
            partial.get(self.url + "/repos")
        partial.save(False)
        opener = Mock()
        restored = self.reader(opener, now=1200)
        with self.assertRaises(DeferredRefresh):
            restored.get(self.url)
        opener.assert_not_called()
        self.assertEqual(restored.entries[self.url]["etag"], '"good"')
        resumed = self.reader(Mock(side_effect=HTTPError(self.url, 304, "", {}, None)), now=2002)
        self.assertEqual(resumed.get(self.url), b"good")

    def test_same_avatar_without_http_validators_is_not_reencoded(self):
        url = "https://avatars.githubusercontent.com/u/1"
        decode = Mock(return_value=b"thumbnail")
        first = self.reader(Mock(return_value=self.response(b"same photo")))
        first.get(url, transform=decode)
        first.save(True)
        opened = Mock(return_value=self.response(b"same photo"))
        second = self.reader(opened)
        self.assertEqual(second.get(url, transform=decode), b"thumbnail")
        self.assertIsNone(opened.call_args.args[0].get_header("Authorization"))
        self.assertFalse(second.save(True))
        decode.assert_called_once()

    def test_429_and_temporary_service_failure(self):
        limited = self.reader(Mock(side_effect=HTTPError(self.url, 429, "", {"Retry-After": "400"}, None)))
        with self.assertRaises(DeferredRefresh):
            limited.get(self.url)
        self.assertEqual(limited.resume, 1400)
        busy = Mock(side_effect=HTTPError(self.url, 503, "", {}, None))
        with self.assertRaises(DeferredRefresh):
            self.reader(busy).get(self.url)
        self.assertEqual(busy.call_count, 2)

    def test_graphql_batches_and_falls_back_for_truncated_or_inaccessible_languages(self):
        repos = [{"full_name": "s/a"}, {"full_name": "s/b"}, {"full_name": "s/c"}]
        ids = {"s/a": "A", "s/b": "B", "s/c": "C"}
        nodes = [{"id": "A", "languages": {"pageInfo": {"hasNextPage": False},
                  "edges": [{"size": 42, "node": {"name": "Dart"}}]}},
                 {"id": "B", "languages": {"pageInfo": {"hasNextPage": True}}}, None]
        opened = Mock(return_value=self.response(json.dumps({"data": {"nodes": nodes}}).encode()))
        rest = Mock(side_effect=[{"Python": 8}, {}])
        self.assertEqual(github_data.language_bytes(repos, ids, rest, self.reader(opened)),
                         {"s/a": {"Dart": 42}, "s/b": {"Python": 8}, "s/c": {}})
        self.assertEqual(opened.call_count, 1)
        self.assertEqual([c.args[0] for c in rest.call_args_list], ["/repos/s/b/languages", "/repos/s/c/languages"])

    def test_jakarta_midnight_uses_only_counts_reported_for_365_days(self):
        now = datetime(2026, 12, 3, 17, 5, tzinfo=UTC)
        today = date(2026, 12, 4)
        recorded = {(today - timedelta(days=i)).isoformat(): 0 for i in range(365)}
        recorded[today.isoformat()] = 2
        client = Mock(token="")
        def get(url, **kwargs):
            if "/contributions?" in url:
                return json.dumps(recorded).encode()
            if "/repos?" in url:
                return b"[]"
            if "avatars.githubusercontent.com" in url:
                return b"test avatar"
            return b'{"login":"sun","public_repos":0,"followers":0,"avatar_url":"https://avatars.githubusercontent.com/u/1"}'
        client.get.side_effect = get
        cfg = {"username": "sun", "contribution_timezone": "Asia/Jakarta", "featured_mode": "manual",
               "featured": [], "featured_limit": 4}
        data, _ = github_data.fetch(cfg, client=client, now=now)
        self.assertEqual(data["as_of"], today.isoformat())
        self.assertEqual(data["days"], recorded)
        self.assertEqual(sum(data["days"].values()), 2)
        self.assertEqual(data["commits"], [])
        del recorded[today.isoformat()]
        with self.assertRaises(DeferredRefresh):
            github_data.fetch(cfg, client=client, now=now)


class IncrementalRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = refresh.read_json(refresh.ROOT / "config.json")
        cls.snapshot = refresh.read_json(refresh.ROOT / "data/public.json")
        cls.avatar = (refresh.ROOT / "data/avatar.png").read_bytes()
        cls.at = 10_000
        cls.baseline = {**refresh.signatures(refresh.ROOT, cls.cfg, cls.snapshot, cls.avatar),
                        "hero": {**refresh.hero_inputs(refresh.ROOT, cls.snapshot["commits"]),
                                 "rendered_at": cls.at}}

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        for folder in ("assets", "data", "preview"):
            shutil.copytree(refresh.ROOT / folder, self.out / folder)
        shutil.copy(refresh.ROOT / "README.md", self.out / "README.md")

    def update(self, data, avatar=None, now=None, last=None, previous=None):
        with patch.object(profile, "render_vectors", wraps=profile.render_vectors) as render:
            state, changed, due = refresh.refresh_data(
                self.out, self.cfg, previous or self.snapshot, data,
                self.avatar, avatar or self.avatar, last or self.baseline, now or self.at + 300)
        names = render.call_args.kwargs["only"] if render.called else set()
        return state, changed, due, names

    def test_noop_skips_all_renderers_and_public_writes(self):
        _, changed, due, names = self.update(self.snapshot, now=self.at + 2 * refresh.SIX_HOURS)
        self.assertFalse(changed or due or names)
        cache = self.out / "runner-cache"
        self.assertTrue(refresh.save_state(self.out, cache, "head", self.baseline, False))
        self.assertFalse(refresh.save_state(self.out, cache, "head", self.baseline, False))
        self.assertFalse((self.out / refresh.STATE).exists())

    def test_followers_projects_and_calendar_update_their_own_outputs(self):
        data = copy.deepcopy(self.snapshot)
        data["followers"] += 1
        self.assertEqual(self.update(data)[3], {"stats.svg", "stats-mobile.svg"})
        data = copy.deepcopy(self.snapshot)
        item = data["projects"][0]
        for r in data["repos"] + data["projects"]:
            if r["full_name"] == item["full_name"]:
                r["description"] = "A test change to one project description."
        self.assertEqual(self.update(data)[3], {"project-1.svg"})
        data = copy.deepcopy(self.snapshot)
        data["days"][max(data["days"])] += 1
        self.assertEqual(self.update(data)[3], {n for n in self.baseline["vectors"]
                                               if n.startswith(("city", "arcade", "stats"))})

    def test_avatar_moons_and_new_repositories(self):
        buf = io.BytesIO()
        Image.new("RGB", (192, 192), (32, 42, 52)).save(buf, format="PNG")
        names = self.update(self.snapshot, avatar=buf.getvalue())[3]
        self.assertEqual(names, {n for n in self.baseline["vectors"] if n.startswith(("solar", "about"))})
        data = copy.deepcopy(self.snapshot)
        repo = dict(data["repos"][0], full_name="example/test", name="test",
                    pushed_at=data["as_of"] + "T23:59:59Z", language="Dart", fork=False, stargazers_count=3)
        data["repos"].append(repo)
        data["repo_bytes"][repo["full_name"]] = {"Dart": 24}
        data["languages"]["Dart"] = data["languages"].get("Dart", 0) + 24
        names = self.update(data)[3]
        self.assertEqual(names, {n for n in self.baseline["vectors"] if n.startswith(("solar", "stats"))})
        saved = refresh.read_json(self.out / "data/public.json")
        self.assertEqual(saved["languages"]["Dart"], data["languages"]["Dart"])
        self.assertEqual(len(saved["repos"]), len(self.snapshot["repos"]) + 1)

    def test_commit_is_published_now_and_hero_catches_up_once(self):
        data = copy.deepcopy(self.snapshot)
        data["commits"][0]["message"] = "A different public commit message"
        state, changed, due, names = self.update(data)
        self.assertTrue(changed)
        self.assertFalse(due or names)
        self.assertEqual(refresh.read_json(self.out / "data/public.json")["commits"], data["commits"])
        at = self.at + refresh.SIX_HOURS
        _, changed, due, names = self.update(data, now=at, previous=data, last=state)
        self.assertTrue(due)
        self.assertFalse(changed or names)
        def render_hero(commits, dest):
            for name in refresh.HERO:
                (dest / name).write_bytes(b"test render")
        with patch("studio.hero.render", side_effect=render_hero) as heavy:
            ready, changed = refresh.refresh_hero(self.out, state, data, at)
            self.assertTrue(changed)
            self.assertEqual(refresh.refresh_hero(self.out, ready, data, at + 2 * refresh.SIX_HOURS), (ready, False))
            heavy.assert_called_once()
        (self.out / "assets/hero.webp").unlink()
        self.assertTrue(refresh.hero_due(ready["hero"], refresh.hero_inputs(refresh.ROOT, data["commits"]),
                                         self.out / "assets", at + 1))

    def test_api_failure_preserves_complete_previous_tree(self):
        subprocess.run(["git", "init", "-q", str(self.out)], check=True)
        subprocess.run(["git", "-C", str(self.out), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.out), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "-qm", "Offline test fixture"], check=True)
        with tempfile.TemporaryDirectory() as cache, patch.object(refresh, "last_state", return_value=self.baseline), \
             patch.object(github_data, "fetch", side_effect=DeferredRefresh("incomplete calendar")), \
             patch.object(profile, "render_vectors") as vectors:
            refresh.run("data", self.out, Path(cache))
            vectors.assert_not_called()
        self.assertEqual(subprocess.check_output(["git", "-C", str(self.out), "status", "--porcelain"]), b"")


if __name__ == "__main__":
    unittest.main()
