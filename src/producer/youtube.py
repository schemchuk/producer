"""YouTube Data API with a cache and daily slices of the quota (T10, ADR 003).

Five calls are used: `search.list` (100 units), `channels.list` and `videos.list` (1 unit
for up to 50 ids), `playlistItems.list` (1 unit, a channel's newest uploads, T19) and
`commentThreads.list` (1 unit, a video's newest top-level comments, T27).
Every answer is kept in `cache/youtube.sqlite` of the data clone, so the same question
inside its refresh window costs 0 units. Units are counted per quota day
(YouTube resets the quota at midnight Pacific time): the market scan may spend 8 000 a day,
the remaining 2 000 stay for own channels and retries. A call that would cross its limit is
not sent: `BudgetError` stops the run first.

The API key comes from `YOUTUBE_API_KEY` (environment, then `.env`). It is never written to
the cache and never shown in an error.
"""

from __future__ import annotations

import json
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from brain.telegram import load_env

from producer import sources
from producer.config import REPO_ROOT, Config

ENV_FILE = REPO_ROOT / ".env"
KEY_ENV = "YOUTUBE_API_KEY"
CACHE = Path("cache") / "youtube.sqlite"
API = "https://www.googleapis.com/youtube/v3/"
QUOTA_DAY = ZoneInfo("America/Los_Angeles")

COST = {"search": 100, "channels": 1, "videos": 1, "playlistItems": 1, "commentThreads": 1}
DAILY_UNITS = 10_000
SCAN_UNITS = 8_000  # the market scan; the rest is kept for own channels and retries
BATCH = 50  # ids per channels.list / videos.list call

Purpose = Literal["scan", "own"]
LIMITS: dict[Purpose, int] = {"scan": SCAN_UNITS, "own": DAILY_UNITS}

Fetch = Callable[[str, Mapping[str, str]], dict[str, Any]]
Clock = Callable[[], datetime]


class YouTubeError(Exception):
    """The API refused or could not be reached."""


class BudgetError(YouTubeError):
    """The call would cross today's limit for its purpose; it was not sent."""


@dataclass(frozen=True)
class Windows:
    """How long an answer stays fresh before it is fetched again."""

    search: timedelta = timedelta(days=7)
    channel: timedelta = timedelta(days=7)
    video: timedelta = timedelta(days=1)
    comments: timedelta = timedelta(hours=6)


def load_key(path: Path = ENV_FILE, environ: Mapping[str, str] | None = None) -> str:
    env = os.environ if environ is None else environ
    key = env.get(KEY_ENV) or load_env(path).get(KEY_ENV)
    if not key:
        raise YouTubeError(f"{KEY_ENV} is not set (environment or {path})")
    return key


def http_fetch(key: str, timeout: float = 30) -> Fetch:
    """The real transport: GET `API + endpoint` with the key; errors never show the key."""

    def fetch(endpoint: str, params: Mapping[str, str]) -> dict[str, Any]:
        url = f"{API}{endpoint}"
        sources.check_url(url)  # refused before anything is sent (spec F2, ADR 009)
        query = urllib.parse.urlencode({**params, "key": key})
        try:
            with urllib.request.urlopen(f"{url}?{query}", timeout=timeout) as answer:
                body: dict[str, Any] = json.load(answer)
                return body
        except urllib.error.HTTPError as error:
            raise YouTubeError(f"{endpoint}: HTTP {error.code} {_reason(error)}") from None
        except (urllib.error.URLError, TimeoutError) as error:
            reason = getattr(error, "reason", error)
            raise YouTubeError(f"{endpoint}: not reached ({reason})") from None

    return fetch


def _reason(error: urllib.error.HTTPError) -> str:
    try:
        body = json.load(error)
        errors = body["error"].get("errors") or [{}]
        return str(errors[0].get("reason") or body["error"].get("message", ""))
    except (ValueError, KeyError, TypeError, AttributeError):
        return ""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    endpoint TEXT NOT NULL,
    ask TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (endpoint, ask)
);
CREATE TABLE IF NOT EXISTS spend (
    day TEXT NOT NULL,
    purpose TEXT NOT NULL,
    units INTEGER NOT NULL,
    PRIMARY KEY (day, purpose)
);
"""


def cache_path(cfg: Config) -> Path:
    return cfg.data / CACHE


class Client:
    """Cached, budgeted access to the three calls. Use as a context manager."""

    def __init__(
        self,
        path: Path,
        fetch: Fetch,
        purpose: Purpose = "scan",
        windows: Windows = Windows(),
        clock: Clock = lambda: datetime.now(UTC),
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(_SCHEMA)
        self.fetch = fetch
        self.purpose = purpose
        self.windows = windows
        self.clock = clock

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self.db.close()

    # budget

    def day(self) -> date:
        return self.clock().astimezone(QUOTA_DAY).date()

    def spent(self, purpose: Purpose | None = None) -> int:
        sql = "SELECT COALESCE(SUM(units), 0) FROM spend WHERE day = ?"
        args: tuple[str, ...] = (self.day().isoformat(),)
        if purpose is not None:
            sql += " AND purpose = ?"
            args += (purpose,)
        return int(self.db.execute(sql, args).fetchone()[0])

    def left(self) -> int:
        """Units this client's purpose may still spend today."""
        used = self.spent("scan") if self.purpose == "scan" else self.spent()
        return max(0, min(LIMITS[self.purpose] - used, DAILY_UNITS - self.spent()))

    def _charge(self, endpoint: str) -> None:
        cost = COST[endpoint]
        if cost > self.left():
            raise BudgetError(
                f"{endpoint} costs {cost} units, {self.left()} left today for {self.purpose}"
            )
        # Charged before the call: a failed call is billed by YouTube too.
        with self.db:
            self.db.execute(
                "INSERT INTO spend (day, purpose, units) VALUES (?, ?, ?)"
                " ON CONFLICT (day, purpose) DO UPDATE SET units = units + excluded.units",
                (self.day().isoformat(), self.purpose, cost),
            )

    # cache

    def _cached(self, endpoint: str, ask: str, window: timedelta) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT fetched_at, body FROM answers WHERE endpoint = ? AND ask = ?",
            (endpoint, ask),
        ).fetchone()
        if row is None or self.clock() - datetime.fromisoformat(row[0]) >= window:
            return None
        body: dict[str, Any] = json.loads(row[1])
        return body

    def _keep(self, endpoint: str, ask: str, body: Mapping[str, Any]) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO answers (endpoint, ask, fetched_at, body)"
                " VALUES (?, ?, ?, ?)",
                (endpoint, ask, self.clock().isoformat(), json.dumps(body, ensure_ascii=False)),
            )

    def _call(self, endpoint: str, params: Mapping[str, str]) -> dict[str, Any]:
        self._charge(endpoint)
        return self.fetch(endpoint, params)

    # calls

    def search(self, query: str, **params: str) -> list[dict[str, Any]]:
        """`search.list` items for a query; one page, cached by query and params."""
        ask_params = {"part": "snippet", "maxResults": "50", **params, "q": query}
        ask = json.dumps(ask_params, sort_keys=True, ensure_ascii=False)
        body = self._cached("search", ask, self.windows.search)
        if body is None:
            body = self._call("search", ask_params)
            self._keep("search", ask, body)
        return list(body.get("items", []))

    def channels(self, ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        return self._by_id(
            "channels", ids, "snippet,statistics,contentDetails", self.windows.channel
        )

    def videos(self, ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        return self._by_id("videos", ids, "snippet,statistics,contentDetails", self.windows.video)

    def uploads(self, playlist_id: str) -> list[str]:
        """Video ids of a channel's uploads playlist, newest first; one page of 50, cached."""
        params = {"part": "contentDetails", "maxResults": str(BATCH), "playlistId": playlist_id}
        ask = json.dumps(params, sort_keys=True)
        body = self._cached("playlistItems", ask, self.windows.video)
        if body is None:
            body = self._call("playlistItems", params)
            self._keep("playlistItems", ask, body)
        return [
            str(item["contentDetails"]["videoId"])
            for item in body.get("items", [])
            if item.get("contentDetails", {}).get("videoId")
        ]

    def comments(self, video_id: str) -> list[dict[str, Any]]:
        """A video's newest top-level comment threads (one page of 100, plain text), cached.

        Comments turned off on a video answer 403 `commentsDisabled`: no comments, not an error.
        """
        params = {
            "part": "snippet",
            "videoId": video_id,
            "maxResults": "100",
            "order": "time",
            "textFormat": "plainText",
        }
        ask = json.dumps(params, sort_keys=True)
        body = self._cached("commentThreads", ask, self.windows.comments)
        if body is None:
            try:
                body = self._call("commentThreads", params)
            except YouTubeError as error:
                if "commentsDisabled" not in str(error):
                    raise
                body = {"items": []}
            self._keep("commentThreads", ask, body)
        return list(body.get("items", []))

    def _by_id(
        self, endpoint: str, ids: Iterable[str], part: str, window: timedelta
    ) -> dict[str, dict[str, Any]]:
        """Items by id; only ids missing or stale in the cache are fetched, 50 per call.

        An id the API does not return (deleted, private) is cached as missing too, so it is
        not asked again inside its window.
        """
        wanted = list(dict.fromkeys(ids))
        found: dict[str, dict[str, Any]] = {}
        stale: list[str] = []
        for item_id in wanted:
            cached = self._cached(endpoint, item_id, window)
            if cached is None:
                stale.append(item_id)
            elif cached:
                found[item_id] = cached
        for start in range(0, len(stale), BATCH):
            batch = stale[start : start + BATCH]
            body = self._call(endpoint, {"part": part, "id": ",".join(batch)})
            items = {item["id"]: item for item in body.get("items", [])}
            for item_id in batch:
                self._keep(endpoint, item_id, items.get(item_id, {}))
            found.update(items)
        return {item_id: found[item_id] for item_id in wanted if item_id in found}


def open_client(cfg: Config, purpose: Purpose = "scan", fetch: Fetch | None = None) -> Client:
    return Client(cache_path(cfg), fetch or http_fetch(load_key()), purpose)
