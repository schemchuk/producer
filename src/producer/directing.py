"""The weekly block "Режисер" (T36): is the director learning, read from its live clone.

The producer is one of the director's learning sources and watches it learn. Everything is
read, nothing written:

- kept and rolled-back lessons of the week: `git log` trailers `Lesson-Id` and
  `Lesson-Rollback` on the clone's `HEAD` (director `lessons`);
- dropped lessons: `.git/director/dropped.jsonl`;
- the first-answer pass rate per style over 7 days: `.git/director/work.json` (director T22);
- new needs for a check primitive: `knowledge/wanted-checks.yaml` (director T23). Each new one
  becomes a director task, written by the producer session that reads the report (T28).
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

WEEK = timedelta(days=7)
MAX_TITLES = 5
_SEP, _END = "\x1f", "\x1e"
_FORMAT = (
    _SEP.join(
        (
            "%cI",
            "%s",
            "%(trailers:key=Lesson-Id,valueonly,separator=)",
            "%(trailers:key=Lesson-Rollback,valueonly,separator=)",
        )
    )
    + _END
)


@dataclass
class Week:
    kept: list[tuple[str, str]] = field(default_factory=list)  # (id, title)
    rolled_back: list[str] = field(default_factory=list)
    dropped: list[tuple[str, str]] = field(default_factory=list)
    rates: dict[str, tuple[int, int]] = field(default_factory=dict)  # style -> passed, total
    wanted: list[dict[str, Any]] = field(default_factory=list)


class CloneError(Exception):
    """The director's clone cannot be read."""


def _title(subject: str) -> str:
    """`feat(lesson): Craft note: x` -> `Craft note: x`."""
    head, _, rest = subject.partition(": ")
    return rest if rest and head.endswith(")") else subject


def _git_dir(clone: Path) -> Path:
    done = subprocess.run(
        ["git", "-C", str(clone), "rev-parse", "--absolute-git-dir"],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise CloneError(f"{clone} is not a git clone")
    return Path(done.stdout.strip())


def _lessons(clone: Path, since: datetime, week: Week) -> None:
    done = subprocess.run(
        ["git", "-C", str(clone), "log", f"--since={since.isoformat()}", f"--format={_FORMAT}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise CloneError(f"git log in {clone}: {done.stderr.strip()[:200]}")
    for record in done.stdout.split(_END):
        parts = record.strip("\n").split(_SEP)
        if len(parts) != 4:
            continue
        _, subject, lesson, rollback = (p.strip() for p in parts)
        if rollback:
            week.rolled_back.append(rollback)
        elif lesson:
            week.kept.append((lesson, _title(subject)))


def _dropped(git_dir: Path, since: datetime, week: Week) -> None:
    path = git_dir / "director" / "dropped.jsonl"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
            at = datetime.fromisoformat(entry["at"])
        except (ValueError, KeyError, TypeError):
            continue
        if at >= since:
            week.dropped.append((str(entry.get("id", "?")), str(entry.get("title", ""))))


def _rates(git_dir: Path, today: date, week: Week) -> None:
    """The newest day's 7-day first-answer pass rate per style, on or before today."""
    path = git_dir / "director" / "work.json"
    try:
        days = json.loads(path.read_text(encoding="utf-8")).get("days", {})
    except (FileNotFoundError, ValueError, AttributeError):
        return
    known = sorted(d for d in days if d <= today.isoformat())
    if not known:
        return
    for style, rate in sorted(days[known[-1]].items()):
        try:
            passed, total = (int(n) for n in rate["week"])
        except (KeyError, TypeError, ValueError):
            continue
        week.rates[style] = (passed, total)


def _wanted(clone: Path, since: date, week: Week) -> None:
    path = clone / "knowledge" / "wanted-checks.yaml"
    try:
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    except (FileNotFoundError, yaml.YAMLError):
        return
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        asked = item.get("first_asked")
        try:
            day = asked if isinstance(asked, date) else date.fromisoformat(str(asked))
        except ValueError:
            continue
        if day >= since:
            week.wanted.append(item)


def read(clone: Path, now: datetime) -> Week:
    """The director's week up to `now` (aware), read from its clone."""
    git_dir = _git_dir(clone)
    since = now - WEEK
    week = Week()
    _lessons(clone, since, week)
    _dropped(git_dir, since, week)
    _rates(git_dir, now.date(), week)
    _wanted(clone, since.date(), week)
    return week


def _titles(items: list[tuple[str, str]]) -> list[str]:
    lines = [f"  – {title or lesson_id}" for lesson_id, title in items[:MAX_TITLES]]
    if len(items) > MAX_TITLES:
        lines.append(f"  …і ще {len(items) - MAX_TITLES}.")
    return lines


def lines(week: Week) -> list[str]:
    out = [
        f"Режисер за тиждень: уроків збережено {len(week.kept)}, відкинуто "
        f"{len(week.dropped)}, відкочено {len(week.rolled_back)}."
    ]
    if week.kept:
        out += _titles(week.kept)
    else:
        out.append("Збережених уроків за тиждень нема.")
    if week.rolled_back:
        out.append("Відкочено: " + ", ".join(week.rolled_back) + ".")
    if week.rates:
        rates = "; ".join(f"{s} {p} з {t}" for s, (p, t) in week.rates.items())
        out.append(f"План з першої відповіді, за 7 днів: {rates}.")
    else:
        out.append("План з першої відповіді: режисер ще не записав жодного.")
    if week.wanted:
        out.append(f"Нові запити на перевірку: {len(week.wanted)}, задачі режисеру пишу сам.")
        out += [f"  – {w.get('id', '?')}: {w.get('checks', '')}" for w in week.wanted]
    return out


def block(clone: Path | None, now: datetime) -> list[str]:
    """The report's block "Режисер"; one plain line when the clone cannot be read."""
    if clone is None:
        return []
    if not clone.is_dir():
        return [f"Режисер: клон {clone} не знайшов, блок пропущено."]
    try:
        return lines(read(clone, now))
    except CloneError as error:
        return [f"Режисер: не прочитав ({error})."]
