"""Read public data. A refresh either has a complete calendar or raises an error."""

import base64
import io
import json
import re
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from PIL import Image, ImageOps

from .http_cache import DeferredRefresh

API = "https://api.github.com"
SITE = "https://github.com"
REPO = re.compile(r"[A-Za-z0-9.-]+/[A-Za-z0-9_.-]+")


def request(url, *, token="", accept=None):
    headers = {"User-Agent": "sun-pixel-studio-profile", "Accept-Language": "en-US"}
    if accept:
        headers["Accept"] = accept
    if urlparse(url).netloc == "api.github.com":
        headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
        if token:
            headers["Authorization"] = "Bearer " + token
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=35) as resp:
                return resp.read()
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(min(15, int(exc.headers.get("Retry-After", 2 ** (attempt + 1)))))
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))


class PublicCalendar(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.dates = {}
        self.tips = {}
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-date") and a.get("id"):
            self.dates[a["id"]] = a["data-date"]
        if tag == "tool-tip" and a.get("for"):
            self.current = a["for"]
            self.tips[self.current] = ""

    def handle_data(self, data):
        if self.current:
            self.tips[self.current] += data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.current = None

    def counts(self):
        output = {}
        for key, day in self.dates.items():
            tip = self.tips.get(key, "").strip()
            m = re.match(r"^(No|[\d,]+) contributions? on\b", tip, re.IGNORECASE)
            if not m:
                raise DeferredRefresh(f"GitHub calendar count missing for {day}")
            output[day] = 0 if m[1].lower() == "no" else int(m[1].replace(",", ""))
        return output


def calendar_values(body):
    parser = PublicCalendar()
    parser.feed(body.decode())
    return json.dumps(parser.counts(), separators=(",", ":")).encode()


def read_calendar(login, end, client=None):
    start = end - timedelta(days=364)
    gathered = {}
    for year in range(start.year, end.year + 1):
        query = urlencode({"from": f"{year}-01-01", "to": min(end, date(year, 12, 31)).isoformat()})
        url = f"{SITE}/users/{login}/contributions?{query}"
        counts = client.get(url, transform=calendar_values) if client else calendar_values(request(url))
        gathered.update(json.loads(counts))
    days = {}
    for i in range(365):
        day = (start + timedelta(days=i)).isoformat()
        if day not in gathered:
            raise DeferredRefresh("Incomplete public calendar: " + day)
        days[day] = gathered[day]
    return days


class Pinned(HTMLParser):
    """Read GitHub's public pinned-repository anchors across the two markup versions."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.names = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag != "a":
            return
        is_repo = "codeRepository" in a.get("itemprop", "").split()
        if not is_repo and '"PINNED_REPO"' not in a.get("data-hydro-click", ""):
            return
        name = a.get("href", "").strip("/")
        if REPO.fullmatch(name) and name not in self.names:
            self.names.append(name)


def featured_names(config, login, read=None):
    chosen = config["featured"]
    mode = config["featured_mode"]
    if mode not in ("manual", "pinned"):
        raise ValueError("featured_mode must be manual or pinned")
    if mode == "pinned":
        pins = Pinned()
        pins.feed((read or request)(f"{SITE}/{login}").decode())
        chosen = pins.names or chosen
    chosen = list(dict.fromkeys(chosen))[: int(config["featured_limit"])]
    if any(not REPO.fullmatch(n) for n in chosen):
        raise ValueError("Featured projects use owner/repo syntax")
    return chosen


def repo_summary(item):
    if item.get("private") or item.get("visibility", "public") != "public":
        raise ValueError("A private project cannot be included")
    return {
        k: item.get(k)
        for k in (
            "full_name",
            "name",
            "html_url",
            "description",
            "language",
            "stargazers_count",
            "fork",
            "pushed_at",
        )
    }


def readme_summary(repo, api):
    try:
        file = api("/repos/" + repo["full_name"] + "/readme")
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if file.get("encoding") != "base64":
        return None
    body = base64.b64decode(file["content"]).decode("utf-8", errors="replace")
    body = re.sub(r"<!--.*?-->|```.*?```|~~~.*?~~~", "", body, flags=re.DOTALL)
    for paragraph in re.split(r"\n\s*\n", body):
        s = " ".join(paragraph.split())
        if not s or s[0] in "#|<>![]*-" or re.match(r"\d+[.)]", s):
            continue
        s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s).replace("**", "").replace("`", "")
        if len(s.split()) >= 4:
            return s[:240]
    return None


def latest_commits(pool, login, api, limit=8):
    found = {}
    for repo in sorted(pool, key=lambda item: item["pushed_at"] or "", reverse=True):
        times = sorted((v["date"] for v in found.values()), reverse=True)
        if len(times) >= limit and (repo["pushed_at"] or "") < times[limit - 1]:
            break
        name = repo["full_name"]
        try:
            commits = api(f"/repos/{name}/commits?" + urlencode({"author": login, "per_page": limit}))
        except HTTPError as exc:
            if exc.code == 409:  # GitHub's empty-repository response
                continue
            raise
        for c in commits:
            msg = c["commit"]["message"].splitlines()
            val = {
                "repo": name,
                "sha": c["sha"],
                "message": msg[0] if msg else "",
                "date": c["commit"]["committer"]["date"],
            }
            found.setdefault(c["sha"], val)
    return sorted(found.values(), key=lambda row: (row["date"], row["sha"]), reverse=True)[:limit]


def thumbnail(raw):
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    out = io.BytesIO()
    ImageOps.fit(image, (192, 192), method=Image.Resampling.LANCZOS).save(out, format="PNG", optimize=True)
    return out.getvalue()


def language_bytes(repos, node_ids, api, client):
    """One GraphQL read per 50 public repositories, with exact REST pagination fallback."""
    by_id = {node_ids[r["full_name"]]: r["full_name"] for r in repos if r["full_name"] in node_ids}
    sizes = {}
    ids = list(by_id)
    if client and client.token:
        query = """query($ids:[ID!]!) { nodes(ids:$ids) { ... on Repository {
          id languages(first:100) { pageInfo { hasNextPage } edges { size node { name } } }
        } } }"""
        for i in range(0, len(ids), 50):
            payload = json.dumps({"query": query, "variables": {"ids": ids[i:i + 50]}}).encode()
            req = Request(API + "/graphql", data=payload, headers={
                "User-Agent": "sun-pixel-studio-profile", "Content-Type": "application/json",
            })
            req.add_unredirected_header("Authorization", "Bearer " + client.token)
            try:
                with client.send(req) as response:
                    result = json.load(response)
                    reset = response.headers.get("X-RateLimit-Reset")
            except HTTPError as exc:
                if exc.code != 403:
                    raise
                exc.close()
                break  # Some installation tokens allow REST reads but lack GraphQL access.
            if result.get("errors"):
                if any(e.get("type") == "RATE_LIMITED" or "rate limit" in e.get("message", "").lower()
                       for e in result["errors"]):
                    client.resume = max(client.clock() + 60, float(reset or 0) + 1)
                    raise DeferredRefresh("GitHub GraphQL rate limit")
                break
            for node in (result.get("data") or {}).get("nodes") or []:
                if not node or node.get("id") not in by_id or not node.get("languages"):
                    continue
                langs = node["languages"]
                if not langs["pageInfo"]["hasNextPage"]:
                    sizes[by_id[node["id"]]] = {e["node"]["name"]: e["size"] for e in langs["edges"]}
    for r in repos:
        name = r["full_name"]
        if name not in sizes:
            sizes[name] = api("/repos/" + name + "/languages")
    if any(type(n) is not int or n < 0 for row in sizes.values() for n in row.values()):
        raise DeferredRefresh("Invalid language byte count")
    return sizes


def fetch(config, *, token="", client=None, now=None):
    login = config["username"]
    if not re.fullmatch(r"[a-zA-Z0-9-]+", login):
        raise ValueError("Invalid GitHub username")

    def api(path):
        return json.loads(client.get(API + path) if client else request(API + path, token=token))

    profile = api("/users/" + login)
    if profile.get("login", "").casefold() != login.casefold() or type(profile.get("followers")) is not int:
        raise DeferredRefresh("Incomplete GitHub account response")
    repos = []
    node_ids = {}
    for page in range(1, 1000):
        batch = api(f"/users/{login}/repos?type=owner&per_page=100&page={page}")
        for repo in batch:
            if not repo["private"] and repo["owner"]["login"].casefold() == login.casefold():
                repos.append(repo_summary(repo))
                if repo.get("node_id"):
                    node_ids[repo["full_name"]] = repo["node_id"]
        if len(batch) < 100:
            break
    repos.sort(key=lambda r: r["full_name"].casefold())
    if len(repos) != profile["public_repos"] or len({r["full_name"] for r in repos}) != len(repos):
        raise DeferredRefresh("Repository enumeration changed during refresh")
    by_name = {r["full_name"].lower(): r for r in repos}
    projects = []
    for name in featured_names(config, login, client.get if client else None):
        repo = by_name.get(name.lower()) or repo_summary(api("/repos/" + name))
        if not repo.get("description") and not config.get("descriptions_if_empty", {}).get(repo["full_name"]):
            repo["readme_summary"] = readme_summary(repo, api)
        projects.append(repo)
    code_repos = [r for r in repos if not r["fork"] and r["name"].casefold() != login.casefold()]
    languages = Counter()
    repo_bytes = language_bytes(code_repos, node_ids, api, client)
    for sizes in repo_bytes.values():
        languages.update(sizes)
    pool = {r["full_name"]: r for r in repos + projects}
    commits = latest_commits(pool.values(), login, api)
    now = now or datetime.now(UTC)
    today = now.astimezone(ZoneInfo(config.get("contribution_timezone", "UTC"))).date()
    push_day = now.astimezone(UTC).date()
    cutoff = push_day - timedelta(days=89)
    # Public repository push timestamps also cover pushes whose event fell outside GitHub's public event feed.
    pushes = [
        {"repo": r["full_name"], "at": r["pushed_at"]}
        for r in code_repos
        if r["pushed_at"] and cutoff <= date.fromisoformat(r["pushed_at"][:10]) <= push_day
    ]
    pushes.sort(key=lambda x: (x["at"], x["repo"]), reverse=True)
    avatar_url = profile["avatar_url"]
    if urlparse(avatar_url).hostname != "avatars.githubusercontent.com":
        raise ValueError("Unexpected avatar host")
    avatar = client.get(avatar_url, transform=thumbnail) if client else thumbnail(request(avatar_url))
    # Our own image-refresh commits move the profile repository's push timestamp.
    # It is used above to find author commits, but no art or metric consumes it afterward.
    for item in repos + projects:
        if item["full_name"].casefold() == f"{login}/{login}".casefold():
            item.pop("pushed_at", None)
    snapshot = {
        "as_of": today.isoformat(),
        "username": login,
        "avatar_url": avatar_url,
        "followers": profile["followers"],
        "repos": repos,
        "projects": projects,
        "repo_bytes": repo_bytes,
        "languages": dict(sorted(languages.items(), key=lambda kv: (-kv[1], kv[0]))),
        "pushes": pushes[:3],
        "commits": commits,
        "days": read_calendar(login, today, client),
    }
    return snapshot, avatar
