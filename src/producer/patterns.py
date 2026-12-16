"""What the channels that grew fast from zero have in common (T33, spec F1/F12).

The market scan keeps one card per channel with what it shows and how it is made. This
module groups the cards into the formats of `knowledge/market/formats.yaml` and ranks them by
estimated money per day (T41: a view's price by niche, audience country and length, from
`knowledge/market/value.yaml`; views are named beside it), so the producer learns what
grows from the cards it already has, every day, not only which query to drop. A format is
ranked by the market, never by what the studio can make today: its tools are named, so a
missing one becomes a proposal to him (his word 2026-12-14). Each run is kept in
`records/patterns.json` of the data clone, so the summary can say how a format moved since
the week before.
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

from producer import config, scan, value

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


SHORTS = r"\bshorts\b|vertical|under a minute|\bseconds?\b"
LONG = r"long[- ]?form|\blong videos?\b|\b\d{2,}[- ]minutes?|\bhours?\b"


@dataclass(frozen=True)
class Settings:
    formats: tuple[Format, ...]
    min_channels: int
    top: int
    shorts: str = SHORTS  # regex on `made`: a channel of Shorts (T39)
    long: str = LONG  # regex on `made`: a channel of long videos (T39)


@dataclass(frozen=True)
class Stat:
    id: str
    name: str
    channels: int
    views_per_day: float  # median
    age_days: float  # median
    shorts: int  # channels of Shorts only (T39: was any "short" in `made`)
    risk: str | None
    tools: tuple[str, ...] = ()  # the most common tools of its channels, from the cards
    long: int = 0  # channels of long videos only (T39)
    long_views_per_day: float | None = None  # their median; None without one (T39)
    value_per_day: float = 0.0  # median estimated money a day, USD (T41)
    long_value_per_day: float | None = None  # the long ones' median money a day (T41)
    cheap: int = 0  # channels from a country whose views sell cheap (T41)


def load(path: Path = FORMATS) -> Settings:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        formats = tuple(Format(**f) for f in doc["formats"])
        for f in formats:
            re.compile(f.match)
        length = doc.get("length") or {}
        shorts, long = str(length.get("shorts", SHORTS)), str(length.get("long", LONG))
        for pattern in (shorts, long):
            re.compile(pattern)
        return Settings(formats, int(doc.get("min_channels", 5)), int(doc.get("top", 3)),
                        shorts, long)  # fmt: skip
    except (OSError, yaml.YAMLError, KeyError, TypeError, AttributeError, re.error) as error:
        raise PatternsError(f"{path}: {error}") from error


def _text(card: dict[str, Any]) -> str:
    return f"{card.get('shows') or ''} {card.get('made') or ''}".lower()


def length(card: dict[str, Any], settings: Settings) -> str:
    """ "shorts", "long" or "unclear" (both kinds named, or neither), from the card's `made`."""
    made = str(card.get("made") or "").lower()
    shorts, long = re.search(settings.shorts, made), re.search(settings.long, made)
    if shorts and not long:
        return "shorts"
    return "long" if long and not shorts else "unclear"


def _views(card: dict[str, Any]) -> float:
    return float(card["numbers"]["views_per_day"]["value"])


def stats(
    cards: list[dict[str, Any]], settings: Settings, prices: value.Prices | None = None
) -> list[Stat]:
    """One line per format with at least one channel, the best (by median money) first.

    Shorts and long videos are counted apart, and the long ones get their own median: a
    format whose views come from Shorts alone must not look like one that grows long videos.
    Money is views priced by the channel's country, its length and the format's niche (T41):
    many cheap views must not outrank fewer views that pay.
    """
    prices = prices or value.load()
    out = []
    for f in settings.formats:
        found = [c for c in cards if re.search(f.match, _text(c))]
        if not found:
            continue
        ages = [float(c["rule"]["age_days"]) for c in found]
        kinds = [length(c, settings) for c in found]
        long = [_views(c) for c, kind in zip(found, kinds, strict=True) if kind == "long"]
        tools = Counter(str(x).lower() for c in found for x in c.get("tools") or [])
        money = [value.per_day(c, kind, prices, f.id) for c, kind in zip(found, kinds, strict=True)]
        long_money = [m for m, kind in zip(money, kinds, strict=True) if kind == "long"]
        out.append(Stat(f.id, f.name, len(found), statistics.median(_views(c) for c in found),
                        statistics.median(ages), kinds.count("shorts"), f.risk,
                        tuple(name for name, _ in tools.most_common(3)), len(long),
                        statistics.median(long) if long else None, statistics.median(money),
                        statistics.median(long_money) if long_money else None,
                        sum(prices.cheap(value.country(c, prices)) for c in found)))  # fmt: skip
    return sorted(out, key=lambda s: (-s.value_per_day, -s.views_per_day))


def best_long(found: list[Stat], settings: Settings) -> Stat | None:
    """The format whose long videos earn most (median money, T41), among those that have at
    least `min_channels` long-video channels and may be proposed; None if none has."""
    fit = [s for s in found if s.risk is None and s.long >= settings.min_channels]
    return max(fit, key=lambda s: s.long_value_per_day or 0.0, default=None)


def unmatched(cards: list[dict[str, Any]], settings: Settings) -> list[dict[str, Any]]:
    """Cards no format catches: what the summary cannot rank yet (T35)."""
    return [c for c in cards if not any(re.search(f.match, _text(c)) for f in settings.formats)]


def ranked(found: list[Stat], settings: Settings) -> list[Stat]:
    """Formats the producer may propose and has enough channels to judge, best first."""
    return [s for s in found if s.risk is None and s.channels >= settings.min_channels]


def audience(cards: list[dict[str, Any]], prices: value.Prices) -> str | None:
    """One line on how many cards come from countries whose views sell cheap (T41).

    A channel without a country of its own counts by the audience its card names (T42); how
    many were so guessed, and how many stay priced as a world mix, is said, so a guess is seen.
    """
    countries = [value.country(c, prices) for c in cards]
    cheap = [c or "" for c in countries if prices.cheap(c)]
    if not cards or not cheap:
        return None
    top = ", ".join(name for name, _ in Counter(cheap).most_common(4))
    text = (f"• Дешева аудиторія: {len(cheap)} з {len(cards)} каналів з країн, де 1000 "
            f"довгих переглядів дають менше ${value.CHEAP} ({top}); їхні перегляди не наша "
            f"мета.")  # fmt: skip
    guessed = sum(1 for c, found in zip(cards, countries, strict=True)
                  if found and not value.own(c))  # fmt: skip
    unknown = countries.count(None)
    if guessed or unknown:
        text += (f" Країну без своєї взято з мови аудиторії в картці: {guessed}; "
                 f"невідома, ціна як для світу: {unknown}.")  # fmt: skip
    return text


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
    out = [f"Ринок: що росте з нуля ({cards} каналів у картках), найкраще за грошима на "
           f"день (оцінка: ніша, країна, Shorts чи довгі):"]  # fmt: skip
    for s in ranked(found, settings)[: settings.top]:
        money = value.money(s.value_per_day)
        text = (f"• {s.name}: {s.channels} каналів, ≈ {money} на день "
                f"({_thousands(s.views_per_day)} переглядів), "
                f"вік {s.age_days:.0f} дн.")  # fmt: skip
        if s.id in old and old[s.id]["channels"] != s.channels:
            text += f" (каналів було {old[s.id]['channels']})"
        text += f" Shorts: {s.shorts}, довгі: {s.long}"
        if s.long_views_per_day is not None:
            text += f" ({_thousands(s.long_views_per_day)} на день)"
        text += "."
        if s.tools:
            text += f" Роблять: {', '.join(s.tools)}."
        out.append(text)
    if best := best_long(found, settings):
        out.append(f"• Найкраще в довгих відео (перегляд Shorts коштує в 10-30 разів менше): "
                   f"{best.name}: {best.long} каналів, ≈ "
                   f"{value.money(best.long_value_per_day or 0.0)} на день "
                   f"({_thousands(best.long_views_per_day or 0.0)} переглядів).")  # fmt: skip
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
    prices = value.load()
    cards = scan.cards(cfg)
    found = stats(cards, settings, prices)
    loose = unmatched(cards, settings)
    before = record(cfg, found, len(cards), today, len(loose))
    out = lines(found, settings, len(cards), before, loose)
    if line := audience(cards, prices):
        out.append(line)
    return out, moved(found, settings, before)
