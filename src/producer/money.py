"""Distance to money (T45, ADR 015): how far each channel is from YouTube paying it.

The producer's analytics start here. For every project read into the numbers cache it counts
what the Partner Program measures (`knowledge/market/ypp.yaml`): long-video watch hours in the
last 365 days and Shorts views in the last 90 days, against the entry rule that holds when it
could apply (`AHEAD_DAYS` from now), and the pace of the last 28 days, so the line says when
the channel gets there, or that it never does.

Counts come from the projects' own `stats/` exports: a video's lifetime views stand for its
views in the window (an estimate from above for old videos, so the distance is never hidden).
Subscribers are not in the exports; the line says so instead of guessing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from producer import numbers

YPP = Path(__file__).resolve().parents[2] / "knowledge" / "market" / "ypp.yaml"
PACE_DAYS = 28
# No channel of ours can apply sooner than this: it is measured by the rule of that day.
AHEAD_DAYS = 90


class YppFileError(Exception):
    """`ypp.yaml` is missing or wrong."""


@dataclass(frozen=True)
class Entry:
    since: date
    subscribers: int
    watch_hours: float
    shorts_views: int


@dataclass(frozen=True)
class Rules:
    entries: tuple[Entry, ...]  # newest first
    shorts_revenue_from: date
    shorts_revenue_views: int

    def entry(self, day: date) -> Entry:
        for rule in self.entries:
            if rule.since <= day:
                return rule
        raise YppFileError(f"no entry rule for {day}")


@cache
def load(path: Path = YPP) -> Rules:
    try:
        doc: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
        entries = tuple(
            sorted(
                (
                    Entry(
                        e["from"],
                        int(e["subscribers"]),
                        float(e["watch_hours_365d"]),
                        int(e["shorts_views_90d"]),
                    )
                    for e in doc["entry"]
                ),
                key=lambda e: e.since,
                reverse=True,
            )
        )
        if not entries or not all(isinstance(e.since, date) for e in entries):
            raise TypeError("'entry' needs rules with a 'from' date")
        revenue = doc["shorts_revenue"]
        if not isinstance(revenue["from"], date):
            raise TypeError("'shorts_revenue.from' must be a date")
        return Rules(entries, revenue["from"], int(revenue["views_90d"]))
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError) as error:
        raise YppFileError(f"{path}: {error}") from error


@dataclass(frozen=True)
class Distance:
    project: str
    shorts_views_90d: int
    watch_hours_365d: float
    shorts_per_day: float  # pace of the last PACE_DAYS days
    hours_per_day: float
    entry: Entry

    @property
    def shorts_share(self) -> float:
        return self.shorts_views_90d / self.entry.shorts_views

    @property
    def hours_share(self) -> float:
        return self.watch_hours_365d / self.entry.watch_hours

    def shorts_days(self) -> float | None:
        """Days of the current pace to the Shorts line; None if the pace never gets there
        (90 days of the pace stay below it)."""
        if self.shorts_per_day * 90 < self.entry.shorts_views:
            return None
        return max(0.0, (self.entry.shorts_views - self.shorts_views_90d) / self.shorts_per_day)

    def hours_days(self) -> float | None:
        if self.hours_per_day * 365 < self.entry.watch_hours:
            return None
        return max(0.0, (self.entry.watch_hours - self.watch_hours_365d) / self.hours_per_day)


def _day(video: numbers.Video) -> date:
    return date.fromisoformat(video.published_at[:10])


def distance(
    project: str, videos: list[numbers.Video], today: date, rules: Rules | None = None
) -> Distance:
    rules = rules or load()
    own = [v for v in videos if v.project == project]
    shorts = [v for v in own if v.format != "long"]
    longs = [v for v in own if v.format == "long"]
    in_90 = sum(v.views for v in shorts if _day(v) > today - timedelta(days=90))
    hours = sum((v.watch_minutes or 0.0) for v in longs if _day(v) > today - timedelta(days=365))
    hours /= 60
    recent = today - timedelta(days=PACE_DAYS)
    shorts_pace = sum(v.views for v in shorts if _day(v) > recent) / PACE_DAYS
    hours_pace = sum((v.watch_minutes or 0.0) for v in longs if _day(v) > recent) / 60 / PACE_DAYS
    rule = rules.entry(today + timedelta(days=AHEAD_DAYS))
    return Distance(project, in_90, hours, shorts_pace, hours_pace, rule)


def _count(value: float) -> str:
    return f"{value:,.0f}".replace(",", " ")


def _share(value: float) -> str:
    return f"{value * 100:.2f} %" if value < 0.1 else f"{value * 100:.0f} %"


def _when(days: float | None) -> str:
    if days is None:
        return "за цього темпу ніколи"
    if days == 0:
        return "вже є"
    return f"≈ {days:.0f} дн. за цього темпу"


def lines(d: Distance, rules: Rules | None = None, today: date | None = None) -> list[str]:
    rules = rules or load()
    out = [
        f"{d.project}: до монетизації (правило з {d.entry.since}, "
        f"{_count(d.entry.watch_hours)} год або {_count(d.entry.shorts_views)} Shorts за 90 дн.)",
        f"• Shorts за 90 дн.: {_count(d.shorts_views_90d)} з {_count(d.entry.shorts_views)} "
        f"({_share(d.shorts_share)}), темп {_count(d.shorts_per_day)}/день: "
        f"{_when(d.shorts_days())}",
        f"• Години довгих відео за рік: {_count(d.watch_hours_365d)} з "
        f"{_count(d.entry.watch_hours)} ({_share(d.hours_share)}), темп "
        f"{d.hours_per_day:.1f}/день: {_when(d.hours_days())}",
        f"• Підписники ({_count(d.entry.subscribers)} потрібно): у вивантаженнях їх нема.",
    ]
    if today and today < rules.shorts_revenue_from:
        out.append(
            f"• З {rules.shorts_revenue_from} Shorts платять лише каналу з "
            f"{_count(rules.shorts_revenue_views)}+ переглядів Shorts за 90 дн."
        )
    return out


def block(videos: list[numbers.Video], projects: list[str], today: date) -> list[str]:
    """The weekly report's first block: every project's distance to money."""
    if not projects:
        return []
    rules = load()
    out = ["Відстань до грошей:"]
    for project in projects:
        out += lines(distance(project, videos, today, rules), rules, today)
    return out
