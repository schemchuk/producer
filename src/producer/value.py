"""What a view is worth: niche, audience country and length (T41, spec F1/F4).

His word 2026-12-15: "заробити побільше, а не морочити людям пейси величезною кількістю
переглядів. Отже аудиторія також має свою ціну." A view of a finance video watched in the US
and a Shorts view of a kids' song watched in India differ by a factor of a thousand, so the
producer ranks the market by estimated money per day, and names views beside it. The prices
live in `knowledge/market/value.yaml` (medians of creator datasets, an estimate); a channel's
own Analytics replaces them once it has one.
"""

from __future__ import annotations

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
        return Prices(tables["long"], tables["shorts"], tables["niche"],
                      str(doc.get("read", "")), str(doc.get("currency", "USD")))  # fmt: skip
    except (OSError, yaml.YAMLError, KeyError, TypeError, AttributeError, ValueError) as error:
        raise ValueFileError(f"{path}: {error}") from error


def country(card: dict[str, Any]) -> str | None:
    found = (card.get("channel") or {}).get("country")
    return str(found) if found else None


def per_day(card: dict[str, Any], kind: str, prices: Prices, fmt: str | None = None) -> float:
    """Estimated money a day of one channel: views per day x RPM x the niche's factor."""
    views = float(card["numbers"]["views_per_day"]["value"])
    return views / 1000 * prices.rpm(country(card), kind) * prices.factor(fmt)


def money(value: float, currency: str = "USD") -> str:
    sign = "$" if currency == "USD" else f"{currency} "
    if value >= 1000:
        return f"{sign}{value / 1000:.1f} тис."
    return f"{sign}{value:.0f}" if value >= 10 else f"{sign}{value:.1f}"
