"""Read the `stats/v1` files of his projects into a SQLite cache in the data clone (T05).

Files in `stats/v1.1` (T20) add likes, comments, shares, subscribers gained, views by
traffic source and the title and cover version; a v1 file leaves those empty (NULL).
`stats/v1.3` (T43) adds the format (`short`, `long`) and the minutes watched.

Each project's export folder holds one file per video. Every file is checked against its
contract; a file that fails is skipped and named, never half read. The cache is rebuilt
from the files for each project read, so it never holds a video the export dropped.
Videos are joined to their episode and the director's plan by the ids in each file.

Each video carries its look (T30): `drawn` or `classic`. A project that names the day it
switched (`drawn_since` in the config) is read by date: published that day or later (UTC) is
drawn. Without it, a video that names the director's plan is drawn, the rest classic.
`looks` sums each look up for the weekly report: views, average view percentage and engaged
views, classic against drawn.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any, Literal

from producer import contracts
from producer.config import Config, ConfigError, Project

CACHE = Path("cache") / "numbers.sqlite"

# Bumped when the tables change; an older cache is dropped and rebuilt from the files.
_CACHE_VERSION = 5

_SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    project TEXT NOT NULL,
    video_id TEXT PRIMARY KEY,
    episode_id TEXT NOT NULL,
    plan_id TEXT,
    published_at TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    duration_s REAL NOT NULL,
    views INTEGER NOT NULL,
    engaged_views INTEGER,
    average_view_percentage REAL,
    average_view_duration_s REAL,
    retention_status TEXT NOT NULL,
    made_at TEXT NOT NULL,
    contract TEXT NOT NULL,
    likes INTEGER,
    comments INTEGER,
    shares INTEGER,
    subscribers_gained INTEGER,
    title_version TEXT,
    cover_version TEXT,
    totals_source TEXT NOT NULL DEFAULT 'analytics',
    look TEXT NOT NULL DEFAULT 'classic',
    format TEXT NOT NULL DEFAULT 'short',
    watch_minutes REAL
);
CREATE TABLE IF NOT EXISTS retention (
    video_id TEXT NOT NULL REFERENCES videos(video_id) ON DELETE CASCADE,
    elapsed_ratio REAL NOT NULL,
    audience_watch_ratio REAL NOT NULL,
    relative_performance REAL NOT NULL,
    PRIMARY KEY (video_id, elapsed_ratio)
);
CREATE TABLE IF NOT EXISTS timeline (
    video_id TEXT NOT NULL REFERENCES videos(video_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    kind TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    start_s REAL NOT NULL,
    end_s REAL NOT NULL,
    PRIMARY KEY (video_id, position)
);
CREATE TABLE IF NOT EXISTS traffic (
    video_id TEXT NOT NULL REFERENCES videos(video_id) ON DELETE CASCADE,
    source TEXT NOT NULL,
    views INTEGER NOT NULL,
    PRIMARY KEY (video_id, source)
);
CREATE INDEX IF NOT EXISTS videos_episode ON videos(project, episode_id);
CREATE INDEX IF NOT EXISTS videos_plan ON videos(plan_id);
"""


Look = Literal["classic", "drawn"]

# Fewer drawn videos than this and the comparison says "not enough data" (T30).
MIN_DRAWN = 3


@dataclass(frozen=True)
class Skipped:
    path: Path
    reason: str


@dataclass
class Report:
    read: dict[str, list[str]] = field(default_factory=dict)
    skipped: list[Skipped] = field(default_factory=list)
    no_export: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Video:
    project: str
    video_id: str
    episode_id: str
    plan_id: str | None
    published_at: str
    views: int
    average_view_percentage: float | None
    retention_status: str
    totals_source: str = "analytics"
    engaged_views: int | None = None
    look: Look = "classic"
    format: str = "short"  # stats/v1.3 (T43): `long` is a regular video, not a Short
    watch_minutes: float | None = None


def cache_path(cfg: Config) -> Path:
    return cfg.data / CACHE


def connect(cfg: Config) -> sqlite3.Connection:
    """Open the cache in the data clone, creating its tables; the clone must exist."""
    if not cfg.data.is_dir():
        raise ConfigError(f"data clone {cfg.data} does not exist")
    path = cache_path(cfg)
    path.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    if conn.execute("PRAGMA user_version").fetchone()[0] != _CACHE_VERSION:
        with conn:
            for table in ("traffic", "timeline", "retention", "videos"):
                conn.execute(f"DROP TABLE IF EXISTS {table}")
            conn.execute(f"PRAGMA user_version = {_CACHE_VERSION}")
    conn.executescript(_SCHEMA)
    return conn


def _check_file(path: Path, project: Project) -> dict[str, Any]:
    doc = contracts.load(path, "stats")
    if doc["project"] != project.name:
        raise contracts.ContractError(
            f"{path}: project is {doc['project']!r}, the config reads it as {project.name!r}"
        )
    if path.stem != doc["video_id"]:
        raise contracts.ContractError(
            f"{path}: file name does not match video_id {doc['video_id']!r}"
        )
    return doc


def look_of(doc: dict[str, Any], drawn_since: date | None) -> Look:
    """Drawn or classic: by the switch day when the project names one, else by plan id."""
    if drawn_since is not None:
        published = date.fromisoformat(doc["published_at"][:10])
        return "drawn" if published >= drawn_since else "classic"
    return "drawn" if doc["plan_id"] is not None else "classic"


def _insert(conn: sqlite3.Connection, doc: dict[str, Any], look: Look) -> None:
    totals, retention = doc["totals"], doc["retention"]
    packaging = doc.get("packaging", {})
    conn.execute(
        f"INSERT INTO videos VALUES ({', '.join('?' * 25)})",
        (
            doc["project"],
            doc["video_id"],
            doc["episode_id"],
            doc["plan_id"],
            doc["published_at"],
            doc["period"]["start"],
            doc["period"]["end"],
            doc["duration_s"],
            totals["views"],
            totals["engaged_views"],
            totals["average_view_percentage"],
            totals["average_view_duration_s"],
            retention["status"],
            doc["made_at"],
            doc["contract"],
            totals.get("likes"),
            totals.get("comments"),
            totals.get("shares"),
            totals.get("subscribers_gained"),
            packaging.get("title_version"),
            packaging.get("cover_version"),
            totals.get("source", "analytics"),
            look,
            doc.get("format", "short"),
            totals.get("watch_minutes"),
        ),
    )
    conn.executemany(
        "INSERT INTO traffic VALUES (?, ?, ?)",
        [(doc["video_id"], source, views) for source, views in doc.get("traffic", {}).items()],
    )
    conn.executemany(
        "INSERT INTO retention VALUES (?, ?, ?, ?)",
        [
            (
                doc["video_id"],
                p["elapsedVideoTimeRatio"],
                p["audienceWatchRatio"],
                p["relativeRetentionPerformance"],
            )
            for p in retention.get("points", [])
        ],
    )
    conn.executemany(
        "INSERT INTO timeline VALUES (?, ?, ?, ?, ?, ?)",
        [
            (doc["video_id"], i, s["kind"], s["id"], s["start_s"], s["end_s"])
            for i, s in enumerate(doc["timeline"])
        ],
    )


def read_project(conn: sqlite3.Connection, project: Project, report: Report) -> None:
    """Rebuild the cache of one project from its export folder."""
    docs: list[dict[str, Any]] = []
    seen: dict[str, Path] = {}
    for path in sorted(project.stats_dir().glob("*.json")):
        try:
            doc = _check_file(path, project)
        except contracts.ContractError as error:
            report.skipped.append(Skipped(path, str(error)))
            continue
        docs.append(doc)
        seen[doc["video_id"]] = path
    with conn:
        conn.execute("DELETE FROM videos WHERE project = ?", (project.name,))
        for doc in docs:
            try:
                _insert(conn, doc, look_of(doc, project.drawn_since))
            except sqlite3.IntegrityError as error:
                # A video id another project already holds: name it, keep the rest.
                report.skipped.append(Skipped(seen[doc["video_id"]], f"not cached: {error}"))
                continue
            report.read.setdefault(project.name, []).append(doc["video_id"])


def refresh(cfg: Config, names: Iterable[str] = ()) -> Report:
    """Read the named projects, or every project with an export when none is named."""
    wanted = list(names)
    projects = [cfg.project(n) for n in wanted] if wanted else list(cfg.projects)
    report = Report()
    conn = connect(cfg)
    try:
        for project in projects:
            # A project not yet publishing (no folder yet, history-en before its T11) waits
            # quietly in the full read; named on purpose, it still fails clearly.
            not_yet = project.stats is None or not project.stats.is_dir()
            if not_yet and not wanted:
                report.no_export.append(project.name)
                continue
            read_project(conn, project, report)
    finally:
        conn.close()
    return report


def videos(cfg: Config, project: str | None = None) -> list[Video]:
    """Cached videos joined to their episode and plan, by project, episode, then date."""
    conn = connect(cfg)
    try:
        rows = conn.execute(
            "SELECT project, video_id, episode_id, plan_id, published_at, views,"
            " average_view_percentage, retention_status, totals_source, engaged_views, look,"
            " format, watch_minutes"
            " FROM videos"
            " WHERE ? IS NULL OR project = ?"
            " ORDER BY project, episode_id, published_at, video_id",
            (project, project),
        ).fetchall()
    finally:
        conn.close()
    return [Video(*row) for row in rows]


def by_episode(items: Iterable[Video]) -> dict[tuple[str, str], list[Video]]:
    """Videos grouped by (project, episode id)."""
    groups: dict[tuple[str, str], list[Video]] = {}
    for video in items:
        groups.setdefault((video.project, video.episode_id), []).append(video)
    return groups


def by_plan(items: Iterable[Video]) -> dict[str, list[Video]]:
    """Videos made from a director's plan, grouped by plan id; videos without a plan left out."""
    groups: dict[str, list[Video]] = {}
    for video in items:
        if video.plan_id is not None:
            groups.setdefault(video.plan_id, []).append(video)
    return groups


@dataclass(frozen=True)
class LookSummary:
    """One look of one project: its videos, oldest first, and their middle numbers."""

    videos: tuple[Video, ...]
    views: float | None
    average_view_percentage: float | None
    engaged_views: float | None

    @property
    def count(self) -> int:
        return len(self.videos)


def _median(values: Iterable[float | int | None]) -> float | None:
    """The median of the values YouTube gave; None when it gave none (never a 0)."""
    known = [v for v in values if v is not None]
    return median(known) if known else None


def looks(items: Iterable[Video]) -> dict[str, dict[Look, LookSummary]]:
    """Per project, classic and drawn: medians of views, average view % and engaged views.

    Public-counter rows count for views only: YouTube gives them no percentage or engaged
    views, so those medians are over the Analytics rows alone.
    """
    groups: dict[str, dict[Look, list[Video]]] = {}
    for video in items:
        by_look = groups.setdefault(video.project, {"classic": [], "drawn": []})
        by_look[video.look].append(video)
    result: dict[str, dict[Look, LookSummary]] = {}
    for project, by_look in sorted(groups.items()):
        result[project] = {}
        for look, videos_ in by_look.items():
            ordered = tuple(sorted(videos_, key=lambda v: (v.published_at, v.video_id)))
            result[project][look] = LookSummary(
                ordered,
                _median(v.views for v in ordered),
                _median(v.average_view_percentage for v in ordered),
                _median(v.engaged_views for v in ordered),
            )
    return result
