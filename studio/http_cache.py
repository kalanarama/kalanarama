"""Conditional reads and rate-limit backoff for the five-minute GitHub poll."""

import base64
import gzip
import hashlib
import json
import time
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class DeferredRefresh(Exception):
    """GitHub did not provide a fresh, complete response."""


def retry_after(value, now):
    try:
        return now + int(value)
    except (TypeError, ValueError):
        try:
            return parsedate_to_datetime(value).astimezone(timezone.utc).timestamp()
        except (TypeError, ValueError, OverflowError):
            return 0


class ConditionalReads:
    def __init__(self, directory, token="", *, opener=urlopen, clock=time.time, sleep=time.sleep):
        self.path = Path(directory) / "github-http.json.gz"
        self.token, self.open, self.clock, self.sleep = token, opener, clock, sleep
        self.visited = set()
        self.requests = self.hits = 0
        try:
            self.original = gzip.decompress(self.path.read_bytes())
            cache = json.loads(self.original)
        except (OSError, EOFError, ValueError):
            self.original, cache = None, {}
        self.entries = cache.get("responses", {})
        self.verified = self.entries.copy()
        self.resume = cache.get("resume", 0)

    def save(self, complete):
        if complete:
            self.entries = {url: row for url, row in self.entries.items() if url in self.visited}
        else:
            self.entries = self.verified
        while True:
            body = json.dumps({"resume": self.resume, "responses": self.entries}, sort_keys=True).encode()
            if body == self.original:
                return False
            packed = gzip.compress(body, compresslevel=5, mtime=0)
            if len(packed) <= 768 * 1024:
                break
            largest = max(self.entries, key=lambda url: len(self.entries[url]["body"]))
            del self.entries[largest]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_bytes(packed)
        temp.replace(self.path)
        return True

    def send(self, req):
        now = self.clock()
        if now < self.resume:
            raise DeferredRefresh(f"GitHub requested a pause until Unix time {int(self.resume)}")
        self.resume = 0
        for attempt in range(2):
            try:
                self.requests += 1
                return self.open(req, timeout=18)
            except HTTPError as exc:
                now = self.clock()
                retry = retry_after(exc.headers.get("Retry-After"), now)
                exhausted = exc.headers.get("X-RateLimit-Remaining") == "0"
                if exc.code == 429 or (exc.code == 403 and (retry or exhausted or
                        b"rate limit" in exc.read(2048).lower())):
                    reset = float(exc.headers.get("X-RateLimit-Reset") or 0) if exhausted else 0
                    self.resume = max(now + 60, retry, reset + 1)
                    exc.close()
                    raise DeferredRefresh(f"rate limited until Unix time {int(self.resume)}") from exc
                if exc.code not in (500, 502, 503, 504):
                    raise
                exc.close()
                if retry:
                    self.resume = max(now + 1, retry)
                    raise DeferredRefresh("GitHub requested a later retry") from exc
                if attempt:
                    raise DeferredRefresh(f"GitHub returned HTTP {exc.code}") from exc
            except (URLError, TimeoutError, OSError) as exc:
                if attempt:
                    raise DeferredRefresh("GitHub could not be reached") from exc
            self.sleep(2)

    def get(self, url, *, transform=None):
        self.visited.add(url)
        previous = self.entries.get(url, {})
        headers = {
            "User-Agent": "sun-pixel-studio-profile", "Accept-Language": "en-US", "Cache-Control": "no-cache"
        }
        is_api = urlsplit(url).netloc == "api.github.com"
        if is_api:
            headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
        if previous.get("etag"):
            headers["If-None-Match"] = previous["etag"]
        elif previous.get("modified"):
            headers["If-Modified-Since"] = previous["modified"]
        req = Request(url, headers=headers)
        if is_api and self.token:
            req.add_unredirected_header("Authorization", "Bearer " + self.token)
        try:
            with self.send(req) as response:
                body = response.read()
                etag, modified = response.headers.get("ETag"), response.headers.get("Last-Modified")
        except HTTPError as exc:
            if exc.code != 304 or not previous:
                raise
            exc.close()
            self.hits += 1
            return base64.b64decode(previous["body"])
        source_hash = None
        if transform:
            source_hash = hashlib.sha256(body).hexdigest()
            if previous.get("source_hash") == source_hash:
                body = base64.b64decode(previous["body"])
            else:
                body = transform(body)
        if etag or modified or transform:
            self.entries[url] = {
                "etag": etag, "modified": modified, "source_hash": source_hash,
                "body": base64.b64encode(body).decode("ascii"),
            }
        else:
            self.entries.pop(url, None)
        return body
