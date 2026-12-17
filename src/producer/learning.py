"""The learning month (T12, spec F2, criterion 3).

`knowledge/learning.yaml` holds the month: from `start` up to, not including, `end`, at
least one calendar month long. While it runs, every Telegram message the producer sends
must be of kind "working" or "request"; `allow` refuses any other kind before it is sent.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

import yaml

from producer.config import REPO_ROOT

PERIOD_FILE = REPO_ROOT / "knowledge" / "learning.yaml"

Kind = Literal["working", "request", "report", "proposal"]
KINDS: tuple[Kind, ...] = ("working", "request", "report", "proposal")
ALLOWED_WHILE_LEARNING: frozenset[Kind] = frozenset({"working", "request"})


class LearningError(Exception):
    """The month's file is wrong, or a message was refused during the month."""


def add_month(day: date) -> date:
    """The same day one calendar month later (the last day when that month is shorter)."""
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # first day after the month
    # His word may close the month early (T45, his "так" 2026-12-17); nothing else can.
    closed: date | None = None

    def __post_init__(self) -> None:
        if self.end < add_month(self.start):
            raise LearningError(
                f"the learning month must last at least one calendar month: "
                f"{self.start} -> {self.end} is shorter than {self.start} -> "
                f"{add_month(self.start)}"
            )

    def active(self, today: date) -> bool:
        stop = min(self.end, self.closed) if self.closed else self.end
        return self.start <= today < stop

    def day(self, today: date) -> int:
        """Day of the month, counted from 1."""
        return (today - self.start).days + 1

    @property
    def days(self) -> int:
        return (self.end - self.start).days


@cache
def load(path: Path = PERIOD_FILE) -> Period:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise LearningError(f"{path}: cannot read: {error}") from error
    if not isinstance(doc, dict):
        raise LearningError(f"{path}: needs 'start' and 'end'")
    start, end = doc.get("start"), doc.get("end")
    if not isinstance(start, date) or not isinstance(end, date):
        raise LearningError(f"{path}: 'start' and 'end' must be dates (YYYY-MM-DD)")
    closed = doc.get("closed")
    if closed is not None and (not isinstance(closed, date) or not doc.get("closed_by")):
        raise LearningError(f"{path}: 'closed' must be a date and name his word in 'closed_by'")
    return Period(start, end, closed)


def allow(kind: Kind, today: date, period: Period | None = None) -> None:
    """Refuse a message of `kind` that the learning month does not allow; nothing is sent."""
    if kind not in KINDS:
        raise LearningError(f"unknown message kind {kind!r}")
    period = period or load()
    if period.active(today) and kind not in ALLOWED_WHILE_LEARNING:
        raise LearningError(
            f"learning month until {period.end}: only 'working' and 'request' messages are "
            f"sent, not {kind!r}"
        )


def working(period: Period, today: date, lines: list[str]) -> str:
    """The short "working" message of the month: the day, then a few plain lines."""
    head = f"Працюю, вчуся: день {period.day(today)} з {period.days}."
    return "\n".join([head, *lines])
