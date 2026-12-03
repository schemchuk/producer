"""The monetization gate (T13, spec F7, ADR 009, criterion 5).

Own channels live in `records/channels.yaml` of the data clone:

    channels:
      - id: <channel proposal id>
        partner_since: 2027-05-01   # accepted into YPP with ad revenue; empty when not yet
        partner_lost: null          # the day partner status was lost
        income:                     # ad revenue per month, EUR
          "2027-05": 12.5

A channel proposal he said "так" to (`records/proposals.json`) is a channel from that
moment, even before it has a line here. The gate is open only when the newest channel is
monetized and none has fallen; every reason it is closed is said in plain words. Income
recorded in the monthly records (`records/money/<channel>.yaml`, T15) wins over `income` here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from producer import records
from producer.bot import YES, Store
from producer.config import REPO_ROOT

RULES = REPO_ROOT / "knowledge" / "gate.yaml"
CHANNELS = Path("records") / "channels.yaml"
CHANNEL_PREFIX = "channel-"  # ids of channel proposals; other "так / ні" questions differ
_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class GateError(Exception):
    """The gate's rules or the channel records are wrong."""


@dataclass(frozen=True)
class Rules:
    window: int = 3
    share: float = 0.5
    months_below: int = 3


def load_rules(path: Path = RULES) -> Rules:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise GateError(f"{path}: needs 'window', 'share' and 'months_below'")
    window, share, below = doc.get("window"), doc.get("share"), doc.get("months_below")
    if not (isinstance(window, int) and window > 0 and isinstance(below, int) and below > 0):
        raise GateError(f"{path}: 'window' and 'months_below' must be whole numbers above 0")
    if not isinstance(share, int | float) or not 0 < share < 1:
        raise GateError(f"{path}: 'share' must be between 0 and 1")
    return Rules(window, float(share), below)


@dataclass
class Channel:
    id: str
    partner_since: date | None = None
    partner_lost: date | None = None
    income: dict[str, float] = field(default_factory=dict)  # "YYYY-MM" -> EUR

    @property
    def monetized(self) -> bool:
        return self.partner_since is not None and self.partner_lost is None


def _months(first: str, last: str) -> list[str]:
    year, month = int(first[:4]), int(first[5:])
    out = []
    while f"{year:04d}-{month:02d}" <= last:
        out.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def fallen(channel: Channel, rules: Rules) -> str | None:
    """Why the channel has fallen, or None. A month missing between records counts as 0."""
    if channel.partner_lost is not None:
        return f"{channel.id} lost partner status on {channel.partner_lost}"
    if not channel.income:
        return None
    months = _months(min(channel.income), max(channel.income))
    money = [channel.income.get(m, 0.0) for m in months]
    if len(money) < rules.window + rules.months_below:
        return None
    best = max(
        sum(money[i : i + rules.window]) / rules.window
        for i in range(len(money) - rules.window + 1)
    )
    floor = best * rules.share
    recent = money[-rules.months_below :]
    if best > 0 and all(m < floor for m in recent):
        return (
            f"{channel.id} earned below {floor:.2f} EUR a month (half of its best "
            f"{rules.window}-month average {best:.2f}) for {rules.months_below} months "
            f"up to {months[-1]}"
        )
    return None


def _date(value: Any, where: str) -> date | None:
    if value is None or isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise GateError(f"{where} must be a date (YYYY-MM-DD) or empty")


def load_channels(data: Path) -> list[Channel]:
    """Own channels in launch order; none when the file is not there yet."""
    path = data / CHANNELS
    if not path.exists():
        return []
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raw = doc.get("channels") if isinstance(doc, dict) else None
    if not isinstance(raw, list):
        raise GateError(f"{path}: needs a list 'channels'")
    channels = []
    for i, item in enumerate(raw):
        where = f"{path}: channel {i + 1}"
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise GateError(f"{where}: needs an 'id'")
        income = item.get("income") or {}
        if not isinstance(income, dict) or not all(
            isinstance(k, str) and _MONTH.match(k) and isinstance(v, int | float) and v >= 0
            for k, v in income.items()
        ):
            raise GateError(f"{where}: 'income' maps \"YYYY-MM\" to EUR (0 or more)")
        channels.append(
            Channel(
                id=item["id"],
                partner_since=_date(item.get("partner_since"), f"{where} partner_since"),
                partner_lost=_date(item.get("partner_lost"), f"{where} partner_lost"),
                income={k: float(v) for k, v in income.items()},
            )
        )
    if len({c.id for c in channels}) != len(channels):
        raise GateError(f"{path}: channel ids must be unique")
    return channels


@dataclass(frozen=True)
class Verdict:
    open: bool
    reasons: tuple[str, ...]  # why it is closed; empty when open
    channels: tuple[Channel, ...]


def check(data: Path, rules: Rules | None = None) -> Verdict:
    """May a new channel be proposed now? Reads the channel records and the proposals."""
    rules = rules or load_rules()
    channels = load_channels(data)
    known = {c.id for c in channels}
    proposals = [p for p in Store(data).all().values() if p.id.startswith(CHANNEL_PREFIX)]
    reasons = [f"proposal {p.id} waits for his answer" for p in proposals if p.status == "open"]
    agreed = [p for p in sorted(proposals, key=lambda p: p.sent_at) if p.status == YES]
    channels += [Channel(p.id) for p in agreed if p.id not in known]
    for channel in channels:  # monthly records (F11) win over income typed into channels.yaml
        channel.income.update(records.income(data, channel.id))
    reasons += [why for c in channels if (why := fallen(c, rules))]
    if channels and not channels[-1].monetized and channels[-1].partner_lost is None:
        reasons.append(f"{channels[-1].id} is not monetized yet (no ad revenue)")
    return Verdict(not reasons, tuple(reasons), tuple(channels))
