"""What a view is worth: niche, audience country and length (T41, spec F1/F4).

His word 2026-12-15: "заробити побільше, а не морочити людям пейси величезною кількістю
переглядів. Отже аудиторія також має свою ціну." A view of a finance video watched in the US
and a Shorts view of a kids' song watched in India differ by a factor of a thousand, so the
producer ranks the market by estimated money per day, and names views beside it. The prices
live in `knowledge/market/value.yaml` (medians of creator datasets, an estimate); a channel's
own Analytics replaces them once it has one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from producer import config

VALUE = config.REPO_ROOT / "knowledge" / "market" / "value.yaml"
CHEAP = 0.5  # USD per 1 000 long views: below it a country's audience is cheap


class ValueFileError(Exception):
    """The value file cannot be read."""


@dataclass(frozen=True)
class Prices:
    long: dict[str, float]  # country -> RPM of long videos, with "default"
    shorts: dict[str, float]  # country -> RPM of Shorts, with "default"
    niche: dict[str, float]  # format id -> factor against the all-niche median
    read: str = ""
    currency: str = "USD"
    # country -> regex on the card's text (`shows`, `made`, `why`): the audience's language or
    # nation named there, for a channel that has no country of its own (T42)
    audience: tuple[tuple[str, str], ...] = ()

    def guess(self, card: dict[str, Any]) -> str | None:
        """The audience's country a card's own words name, when its channel has none (T42).

        Several countries named: the dearest of them, so a guess never prices a card below
        what its words allow. None when no word names one: the world mix stays.
        """
        text = " ".join(str(card.get(k) or "") for k in ("shows", "made", "why")).lower()
        found = [c for c, pattern in self.audience if re.search(pattern, text)]
        region = str((card.get("channel") or {}).get("language") or "").split("-")[1:]
        if region and len(region[-1]) == 2 and region[-1].isalpha():
            found.append(region[-1].upper())  # "en-IN": the language's region
        return max(found, key=lambda c: self.rpm(c, "long"), default=None)

    def rpm(self, country: str | None, kind: str) -> float:
        """RPM for a channel's country and length; `unclear` is priced as Shorts."""
        table = self.long if kind == "long" else self.shorts
        return table.get((country or "").upper(), table["default"])

    def factor(self, fmt: str | None) -> float:
        return self.niche.get(fmt, 1.0) if fmt else 1.0

    def cheap(self, country: str | None) -> bool:
        """The channel's country is known and its long views sell below CHEAP."""
        return bool(country) and self.rpm(country, "long") < CHEAP


def load(path: Path = VALUE) -> Prices:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        tables = {}
        for key in ("long", "shorts", "niche"):
            table = {str(k): float(v) for k, v in (doc[key] or {}).items()}
            if any(v < 0 for v in table.values()):
                raise TypeError(f"'{key}' holds a negative price")
            tables[key] = table
        for key in ("long", "shorts"):
            if "default" not in tables[key]:
                raise KeyError(f"'{key}' needs a 'default'")
        audience = tuple((str(k).upper(), str(v)) for k, v in (doc.get("audience") or {}).items())
        for _, pattern in audience:
            re.compile(pattern)
        return Prices(tables["long"], tables["shorts"], tables["niche"],
                      str(doc.get("read", "")), str(doc.get("currency", "USD")),
                      audience)  # fmt: skip
    except (
        OSError, yaml.YAMLError, KeyError, TypeError, AttributeError, ValueError, re.error
    ) as error:  # fmt: skip
        raise ValueFileError(f"{path}: {error}") from error


def own(card: dict[str, Any]) -> str | None:
    """The channel's own country, as YouTube gives it."""
    found = (card.get("channel") or {}).get("country")
    return str(found) if found else None


def country(card: dict[str, Any], prices: Prices | None = None) -> str | None:
    """The channel's country; without one, the audience's country its card names (T42)."""
    return own(card) or (prices.guess(card) if prices else None)


def per_day(card: dict[str, Any], kind: str, prices: Prices, fmt: str | None = None) -> float:
    """Estimated money a day of one channel: views per day x RPM x the niche's factor."""
    views = float(card["numbers"]["views_per_day"]["value"])
    return views / 1000 * prices.rpm(country(card, prices), kind) * prices.factor(fmt)


def money(value: float, currency: str = "USD") -> str:
    sign = "$" if currency == "USD" else f"{currency} "
    if value >= 1000:
        return f"{sign}{value / 1000:.1f} тис."
    return f"{sign}{value:.0f}" if value >= 10 else f"{sign}{value:.1f}"
