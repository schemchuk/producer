"""A neighbour's fallback reaches him the same day (T50).

Hivewood's reels 023-025 fell back to its own render with no music for three days; the
journal said so every morning and nobody read it. Once a day this reads the user journal of
the studio's units (`journalctl --user -o json`) for the day's fallbacks and refusals and
names, per project and episode, the first reason. A clean day gives no message. It does not
guess at the fix: the session that reads the message writes the neighbour's task.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

# The studio's units, by name prefix; anything else on the machine is not ours.
STUDIO_UNITS = (
    "hivewood", "producer", "director", "assembly", "postpilot", "beekeeper", "history-en",
)  # fmt: skip
REASON_ROOM = 240  # characters of the first reason in the message

# What counts as a fallback or a refusal, in the words the neighbours log them.
_EPISODE = r"(?:(?P<ep>[0-9]{3}-[0-9]{8}|[a-z0-9][\w.-]*): )?"
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (what, re.compile(_EPISODE + head + r"(?P<why>.*)", re.S))
    for what, head in (
        ("звуки плану не наші", r"plan sounds that fit none of ours: "),
        ("звуки плану без id", r"plan sounds with no id \(not English words\): "),
        ("звуки плану не зроблені", r"plan sounds ElevenLabs did not make: "),
        ("без музики", r"(?:music bed not made|no music bed made) "),
        ("фолбек рендеру", r"assembly path failed, own render instead: "),
    )
)
_FAILED = re.compile(r"(?P<unit>[\w@.-]+\.service): Failed with result '(?P<why>[^']+)'")


class FallbacksError(Exception):
    """The journal could not be read."""


@dataclass
class Event:
    project: str
    episode: str  # "" when the line names none (a failed unit)
    what: str
    reason: str
    count: int = 1
    more: list[str] = field(default_factory=list)  # other kinds seen for the same episode


def _project(unit: str) -> str | None:
    name = unit.removesuffix(".service")
    for prefix in STUDIO_UNITS:
        if name == prefix or name.startswith(prefix + "-") or name.startswith(prefix + "@"):
            return prefix
    return None


def scan(entries: Iterable[Mapping[str, object]]) -> list[Event]:
    """Fallbacks and refusals of the studio's units, one per project and episode, in order.

    A line that names no episode (Hivewood logs the sounds it cannot play that way) belongs
    to the next line of the same unit that names one."""
    events: dict[tuple[str, str], Event] = {}
    pending: dict[str, list[tuple[str, str]]] = {}

    def add(project: str, episode: str, what: str, reason: str) -> None:
        key = (project, episode)
        event = events.get(key)
        if event is None:
            events[key] = Event(project, episode, what, reason)
            return
        event.count += 1
        if what != event.what and what not in event.more:
            event.more.append(what)

    for entry in entries:
        message = entry.get("MESSAGE")
        if not isinstance(message, str):
            continue
        failed = _FAILED.match(message)
        if failed:
            project = _project(failed["unit"])
            if project:
                add(project, failed["unit"], "юніт упав", failed["why"])
            continue
        unit = entry.get("_SYSTEMD_USER_UNIT")
        project = _project(unit) if isinstance(unit, str) else None
        if project is None:
            continue
        for what, pattern in _PATTERNS:
            found = pattern.match(message)
            if not found:
                continue
            episode = found["ep"] or ""
            if not episode:
                pending.setdefault(project, []).append((what, found["why"]))
                break
            for early_what, early_why in pending.pop(project, []):
                add(project, episode, early_what, early_why)
            add(project, episode, what, found["why"])
            break
    for project, rest in pending.items():
        for what, why in rest:
            add(project, "", what, why)
    return list(events.values())


def _short(text: str) -> str:
    one = " ".join(text.split())
    return one if len(one) <= REASON_ROOM else one[: REASON_ROOM - 1] + "…"


def message(events: list[Event], day: date) -> str:
    """One message for him; empty when the day was clean."""
    if not events:
        return ""
    lines = [f"Фолбеки й відмови сусідів за {day.isoformat()}:"]
    for event in events:
        where = f"{event.project} {event.episode}".strip()
        times = f" (×{event.count})" if event.count > 1 else ""
        lines.append(f"• {where}: {event.what}{times}: {_short(event.reason)}")
        if event.more:
            lines.append(f"  також: {', '.join(event.more)}")
    lines.append("Задачу сусідові пише сесія продюсера.")
    return "\n".join(lines)


def read_journal(day: date) -> list[dict[str, object]]:
    """The whole user journal of `day` as JSON entries."""
    command = [
        "journalctl", "--user", "-o", "json", "--no-pager",
        "--since", f"{day.isoformat()} 00:00:00", "--until", f"{day.isoformat()} 23:59:59",
    ]  # fmt: skip
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise FallbacksError(f"journalctl: {error}") from error
    entries = []
    for line in done.stdout.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries
