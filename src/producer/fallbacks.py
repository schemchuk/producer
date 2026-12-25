"""A neighbour's fallback reaches him the same day (T50).

Hivewood's reels 023-025 fell back to its own render with no music for three days; the
journal said so every morning and nobody read it. Once a day this reads the user journal of
the studio's units (`journalctl --user -o json`) for the day's fallbacks and refusals and
names, per project and episode, the first reason. A clean day gives no message. It does not
guess at the fix: the session that reads the message writes the neighbour's task.

Only what still stands is named (T51): a planned restart is no failure, a unit that ran again
and a reel that assembly rendered after its fallback are left out, and the first line says
whether anything is needed from him.

Hivewood's daily cycle and release say nothing when they work and are tried again every 15
minutes, so a stop that did not come back for QUIET while the bot kept running is over (T52).
A run reads the journal from where the last one stopped, so the evening is not lost.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

# The studio's units, by name prefix; anything else on the machine is not ours.
STUDIO_UNITS = (
    "hivewood", "producer", "director", "assembly", "postpilot", "beekeeper", "history-en",
)  # fmt: skip
REASON_ROOM = 240  # characters of the first reason in the message

REPEATED = 3  # failures in a day from which a unit is no passing glitch
OWN_UNIT = "producer-fallbacks.service"  # a run that reports is the proof it works again
_RENDER = "фолбек рендеру"
_NO_VIDEO = "assembly не зробила відео"
_UNIT_DOWN = "юніт упав"
# A bot that sees new code exits with this status for systemd to start it again (T51).
_PLANNED_STATUS = "3"
_CODE_CHANGED = "code changed, exiting"
# Written by assembly's render next to the video; Hivewood removes it when it falls back.
_RENDER_RECORD = "video.mp4.render.json"

QUIET = timedelta(minutes=45)  # three ticks of a 15-minute cycle without the same stop
# Where the last run stopped reading; a run missed for longer than LOOKBACK starts there.
THROUGH = Path("~/.local/share/producer/fallbacks-through.txt")
LOOKBACK = timedelta(days=7)

# What counts as a fallback or a refusal, in the words the neighbours log them.
_EPISODE = r"(?:(?P<ep>[0-9]{3}-[0-9]{8}|[a-z0-9][\w.-]*): )?"
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (what, re.compile(_EPISODE + head + r"(?P<why>.*)", re.S))
    for what, head in (
        ("звуки плану не наші", r"plan sounds that fit none of ours: "),
        ("звуки плану без id", r"plan sounds with no id \(not English words\): "),
        ("звуки плану не зроблені", r"plan sounds ElevenLabs did not make: "),
        ("без музики", r"(?:music bed not made|no music bed made) "),
        (_RENDER, r"assembly path failed, own render instead: "),
        (_NO_VIDEO, r"assembly path failed, no video: "),
    )
)
# Stops that are tried again on the next tick (Hivewood's cycle.py).
_STOPS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("цикл зупинився", re.compile(r"daily cycle stopped: (?P<why>.*)", re.S)),
    (
        "реліз не вдався",
        re.compile(r"(?P<ep>[0-9]{3}-[0-9]{8}): release failed: (?P<why>.*)", re.S),
    ),
)
_FAILED = re.compile(r"(?P<unit>[\w@.-]+\.service): Failed with result '(?P<why>[^']+)'")
_EXITED = re.compile(r"(?P<unit>[\w@.-]+\.service): Main process exited, .*status=(?P<status>\d+)")
_RAN = re.compile(r"(?P<how>Finished|Started) (?P<unit>[\w@.-]+\.service)\b")
_STOPPED = re.compile(r"Stopped (?P<unit>[\w@.-]+\.service)\b")
_RETRY = re.compile(r"(?P<unit>[\w@.-]+\.service): Scheduled restart job")
_GAVE_UP = re.compile(r"(?P<unit>[\w@.-]+\.service): Start request repeated too quickly")

# When assembly last rendered (project, episode); None when it did not.
Rendered = Callable[[str, str], datetime | None]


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
    retrying: bool = False  # a unit systemd is still starting again by itself


def _project(unit: str) -> str | None:
    name = unit.removesuffix(".service")
    for prefix in STUDIO_UNITS:
        if name == prefix or name.startswith(prefix + "-") or name.startswith(prefix + "@"):
            return prefix
    return None


def _when(entry: Mapping[str, object]) -> datetime | None:
    stamp = entry.get("__REALTIME_TIMESTAMP")  # microseconds since the epoch, as text
    if not isinstance(stamp, str) or not stamp.isdigit():
        return None
    return datetime.fromtimestamp(int(stamp) / 1_000_000).astimezone()


def rendered_in(checkouts: Mapping[str, Path]) -> Rendered:
    """Reads the render records in the projects' live checkouts; changes nothing there."""

    def rendered(project: str, episode: str) -> datetime | None:
        checkout = checkouts.get(project)
        if checkout is None:
            return None
        record = checkout / "out" / episode / _RENDER_RECORD
        try:
            return datetime.fromtimestamp(record.stat().st_mtime).astimezone()
        except OSError:
            return None

    return rendered


@dataclass
class _Stop:
    event: Event
    unit: str
    at: datetime | None  # its last occurrence


def _over(stop: _Stop, until: datetime | None, halted: datetime | None) -> bool:
    """Whether later ticks went through: the same stop stayed away long enough while the bot
    ran (`halted`: when it was stopped and not started again)."""
    if stop.at is None or until is None:
        return False
    # A stop still there at midnight ran out of its day, it did not recover.
    midnight = stop.at.replace(hour=23, minute=59, second=59)
    return stop.at + QUIET < min(until, midnight, halted or until)


def scan(
    entries: Iterable[Mapping[str, object]],
    rendered: Rendered | None = None,
    until: datetime | None = None,
) -> list[Event]:
    """Fallbacks and refusals that still stand, one per project and episode, in order.

    A line that names no episode (Hivewood logs the sounds it cannot play that way) belongs
    to the next line of the same unit that names one."""
    events: dict[tuple[str, str], Event] = {}
    pending: dict[str, list[tuple[str, str]]] = {}
    last: dict[tuple[str, str], tuple[str, datetime | None]] = {}  # an episode's last line
    changed: set[str] = set()  # units that said their code changed
    status: dict[str, str] = {}  # a unit's last exit status
    fails: dict[str, int] = {}
    stops: dict[tuple[str, str], _Stop] = {}
    halted: dict[str, datetime | None] = {}  # units stopped and not started again

    def stop_line(project: str, unit: str, message: str, at: datetime | None) -> bool:
        for what, pattern in _STOPS:
            if found := pattern.match(message):
                episode = found.groupdict().get("ep") or ""
                key = (project, episode or found["why"])
                if stop := stops.get(key):
                    stop.event.count += 1
                    stop.at = at
                else:
                    stops[key] = _Stop(Event(project, episode, what, found["why"]), unit, at)
                return True
        return False

    def add(project: str, episode: str, what: str, reason: str) -> Event:
        key = (project, episode)
        event = events.get(key)
        if event is None:
            event = events[key] = Event(project, episode, what, reason)
            return event
        event.count += 1
        if what != event.what and what not in event.more:
            event.more.append(what)
        return event

    def unit_line(message: str, at: datetime | None) -> bool:
        """What systemd says of a unit; True when the line was one of these."""
        if exited := _EXITED.match(message):
            status[exited["unit"]] = exited["status"]
        elif failed := _FAILED.match(message):
            unit, project = failed["unit"], _project(failed["unit"])
            planned = unit in changed and status.get(unit) == _PLANNED_STATUS
            changed.discard(unit)
            status.pop(unit, None)
            if project and unit != OWN_UNIT and not planned:
                fails[unit] = fails.get(unit, 0) + 1
                event = add(project, unit, _UNIT_DOWN, failed["why"])
                event.count, event.retrying = fails[unit], False
        elif ran := _RAN.match(message):
            unit, project = ran["unit"], _project(ran["unit"])
            halted.pop(unit, None)
            # "Started" only says the process is up: a crash loop says it between crashes.
            if project and (ran["how"] == "Finished" or fails.get(unit, 0) < REPEATED):
                events.pop((project, unit), None)
                if ran["how"] == "Finished":
                    fails.pop(unit, None)
        elif stop := _STOPPED.match(message):
            halted[stop["unit"]] = at
        elif retry := _RETRY.match(message):
            unit = retry["unit"]
            if down := events.get((_project(unit) or "", unit)):
                down.retrying = fails[unit] < REPEATED
        elif gave_up := _GAVE_UP.match(message):
            unit = gave_up["unit"]
            if down := events.get((_project(unit) or "", unit)):
                down.retrying = False
        else:
            return False
        return True

    for entry in entries:
        message = entry.get("MESSAGE")
        if not isinstance(message, str) or unit_line(message, _when(entry)):
            continue
        unit = entry.get("_SYSTEMD_USER_UNIT")
        project = _project(unit) if isinstance(unit, str) else None
        if not isinstance(unit, str) or project is None:
            continue
        if message.startswith(_CODE_CHANGED):
            changed.add(unit)
            continue
        if stop_line(project, unit, message, _when(entry)):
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
            last[(project, episode)] = (what, _when(entry))
            break
    for project, rest in pending.items():
        for what, why in rest:
            add(project, "", what, why)
    if rendered is not None:
        for key, (what, at) in last.items():
            # Only when the fallback is the last word: a later build may have gone through
            # assembly and still lack its music.
            if what in (_RENDER, _NO_VIDEO) and at is not None:
                done = rendered(*key)
                if done is not None and done > at:
                    events.pop(key, None)
    standing = [
        stop.event for stop in stops.values() if not _over(stop, until, halted.get(stop.unit))
    ]
    for event in standing:
        event.retrying = event.count < REPEATED
    return [*events.values(), *standing]


def _short(text: str) -> str:
    one = " ".join(text.split())
    return one if len(one) <= REASON_ROOM else one[: REASON_ROOM - 1] + "…"


def message(events: list[Event], day: date, since: datetime | None = None) -> str:
    """One message for him; empty when the day was clean."""
    if not events:
        return ""
    if all(event.retrying for event in events):
        need = "Від тебе нічого: служби ще пробують самі."
    else:
        need = "Від тебе: відкрий вікно продюсера й напиши «розбери вечірні збої»."
    span = f"від {since:%Y-%m-%d %H:%M}" if since else f"за {day.isoformat()}"
    lines = [need, f"Фолбеки й відмови сусідів {span}:"]
    for event in events:
        where = f"{event.project} {event.episode}".strip()
        times = f" (×{event.count})" if event.count > 1 else ""
        lines.append(f"• {where}: {event.what}{times}: {_short(event.reason)}")
        if event.more:
            lines.append(f"  також: {', '.join(event.more)}")
    return "\n".join(lines)


def window(through: Path, now: datetime) -> datetime:
    """Where this run starts reading: where the last one stopped, else yesterday 21:30."""
    evening = (now - timedelta(days=1)).replace(hour=21, minute=30, second=0, microsecond=0)
    try:
        last = datetime.fromisoformat(through.read_text(encoding="utf-8").strip()).astimezone()
    except (OSError, ValueError):
        return evening
    return max(last, now - LOOKBACK)


def mark(through: Path, until: datetime) -> None:
    through.parent.mkdir(parents=True, exist_ok=True)
    through.write_text(until.isoformat() + "\n", encoding="utf-8")


def read_journal(since: datetime, until: datetime) -> list[dict[str, object]]:
    """The user journal between the two moments as JSON entries."""
    command = [
        "journalctl", "--user", "-o", "json", "--no-pager",
        "--since", f"{since:%Y-%m-%d %H:%M:%S}", "--until", f"{until:%Y-%m-%d %H:%M:%S}",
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
