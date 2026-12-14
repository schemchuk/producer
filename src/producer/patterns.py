"""What the channels that grew fast from zero have in common (T33, spec F1/F12).

The market scan keeps one card per channel with what it shows and how it is made. This
module groups the cards into the formats of `knowledge/market/formats.yaml` and ranks them by
views per day, so the producer learns what grows from the cards it already has, every day,
not only which query to drop. A format is ranked by the market, never by what the studio can
make today: its tools are named, so a missing one becomes a proposal to him (his word
2026-12-14). Each run is kept in `records/patterns.json` of the data clone,
so the summary can say how a format moved since the week before.
"""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from producer import config, scan

FORMATS = config.REPO_ROOT / "knowledge" / "market" / "formats.yaml"
LOG = Path("records") / "patterns.json"


class PatternsError(Exception):
    """The formats file cannot be read."""


@dataclass(frozen=True)
class Format:
    id: str
    name: str
    match: str
    risk: str | None = None


@dataclass(frozen=True)
class Settings:
    formats: tuple[Format, ...]
    min_channels: int
    top: int


@dataclass(frozen=True)
class Stat:
    id: str
    name: str
    channels: int
    views_per_day: float  # median
    age_days: float  # median
    shorts: int
    risk: str | None
    tools: tuple[str, ...] = ()  # the most common tools of its channels, from the cards


def load(path: Path = FORMATS) -> Settings:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        formats = tuple(Format(**f) for f in doc["formats"])
        for f in formats:
            re.compile(f.match)
        return Settings(formats, int(doc.get("min_channels", 5)), int(doc.get("top", 3)))
    except (OSError, yaml.YAMLError, KeyError, TypeError, re.error) as error:
        raise PatternsError(f"{path}: {error}") from error


def _text(card: dict[str, Any]) -> str:
    return f"{card.get('shows') or ''} {card.get('made') or ''}".lower()


def stats(cards: list[dict[str, Any]], settings: Settings) -> list[Stat]:
    """One line per format with at least one channel, the best (by median views) first."""
    out = []
    for f in settings.formats:
        found = [c for c in cards if re.search(f.match, _text(c))]
        if not found:
            continue
        views = [float(c["numbers"]["views_per_day"]["value"]) for c in found]
        ages = [float(c["rule"]["age_days"]) for c in found]
        shorts = sum("short" in str(c.get("made") or "").lower() for c in found)
        tools = Counter(str(x).lower() for c in found for x in c.get("tools") or [])
        out.append(Stat(f.id, f.name, len(found), statistics.median(views),
                        statistics.median(ages), shorts, f.risk,
                        tuple(name for name, _ in tools.most_common(3))))  # fmt: skip
    return sorted(out, key=lambda s: -s.views_per_day)


def unmatched(cards: list[dict[str, Any]], settings: Settings) -> list[dict[str, Any]]:
    """Cards no format catches: what the summary cannot rank yet (T35)."""
    return [c for c in cards if not any(re.search(f.match, _text(c)) for f in settings.formats)]


def ranked(found: list[Stat], settings: Settings) -> list[Stat]:
    """Formats the producer may propose and has enough channels to judge, best first."""
    return [s for s in found if s.risk is None and s.channels >= settings.min_channels]


def read_log(cfg: config.Config) -> list[dict[str, Any]]:
    path = cfg.data / LOG
    if not path.exists():
        return []
    weeks: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["weeks"]
    return weeks


def record(
    cfg: config.Config, found: list[Stat], cards: int, today: date, loose: int = 0
) -> dict[str, Any]:
    """Keep this run in the log (one per day, the last wins); the run before it, or {}.

    `loose`: how many cards fell into no format, so a hole in the formats shows over time.
    """
    weeks = [w for w in read_log(cfg) if w["date"] != today.isoformat()]
    before = weeks[-1] if weeks else {}
    weeks.append({"date": today.isoformat(), "cards": cards, "unmatched": loose,
                  "formats": [asdict(s) for s in found]})  # fmt: skip
    path = cfg.data / LOG
    path.parent.mkdir(exist_ok=True)
    text = json.dumps({"weeks": weeks}, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return before


def _thousands(value: float) -> str:
    return f"{value / 1000:.0f} тис." if value >= 1000 else f"{value:.0f}"


def lines(
    found: list[Stat],
    settings: Settings,
    cards: int,
    before: dict[str, Any],
    loose: list[dict[str, Any]] | None = None,
) -> list[str]:
    """The market part of the weekly summary, in Ukrainian.

    `loose`: the cards no format catches; their count and median views are named, so a
    format the file lacks is seen, not hidden behind the top three (T35).
    """
    if not cards:
        return ["Ринок: ще нема жодної картки каналу."]
    old = {f["id"]: f for f in before.get("formats", [])}
    out = [f"Ринок: що росте з нуля ({cards} каналів у картках), найкраще за медіаною "
           f"переглядів на день:"]  # fmt: skip
    for s in ranked(found, settings)[: settings.top]:
        text = (f"• {s.name}: {s.channels} каналів, {_thousands(s.views_per_day)} переглядів "
                f"на день, вік {s.age_days:.0f} дн.")  # fmt: skip
        if s.id in old and old[s.id]["channels"] != s.channels:
            text += f" (каналів було {old[s.id]['channels']})"
        if s.tools:
            text += f" Роблять: {', '.join(s.tools)}."
        out.append(text)
    if loose:
        views = statistics.median(float(c["numbers"]["views_per_day"]["value"]) for c in loose)
        out.append(f"• Без формату: {len(loose)} з {cards} каналів, {_thousands(views)} "
                   f"переглядів на день (медіана); цих форматів у списку ще нема.")  # fmt: skip
    return out


def moved(found: list[Stat], settings: Settings, before: dict[str, Any]) -> bool:
    """The top formats or their channel counts changed since the run before."""
    old = [(f["id"], f["channels"]) for f in before.get("formats", [])
           if f.get("risk") is None and f["channels"] >= settings.min_channels]  # fmt: skip
    new = [(s.id, s.channels) for s in ranked(found, settings)]
    return old[: settings.top] != new[: settings.top]


def run(
    cfg: config.Config, today: date, settings: Settings | None = None
) -> tuple[list[str], bool]:
    """Group the cards, keep the run; the summary lines and whether the top moved."""
    settings = settings or load()
    cards = scan.cards(cfg)
    found = stats(cards, settings)
    loose = unmatched(cards, settings)
    before = record(cfg, found, len(cards), today, len(loose))
    return lines(found, settings, len(cards), before, loose), moved(found, settings, before)
