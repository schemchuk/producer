"""The "fast from zero" rule of the market scan (T09, spec F1, ADR 009).

A channel younger than the rule's age that reached any one of its thresholds is kept and
gets a card. The thresholds live in `knowledge/market/fast-from-zero.yaml`; the model never
decides whether a channel passes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from producer.config import REPO_ROOT

RULE = REPO_ROOT / "knowledge" / "market" / "fast-from-zero.yaml"
MEASURES = ("subscribers", "views")


class RuleError(Exception):
    """The rule file is wrong: missing or bad threshold."""


@dataclass(frozen=True)
class FastRule:
    id: str
    younger_than_days: int
    any_of: dict[str, int]


@dataclass(frozen=True)
class Channel:
    """What the rule needs of a channel; `subscribers` is None when the channel hides it."""

    created: date
    subscribers: int | None
    views: int


@dataclass(frozen=True)
class Pass:
    rule: str
    met: tuple[str, ...]
    age_days: int


def _positive_int(value: Any, what: str, path: Path) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise RuleError(f"{path}: {what} must be a positive whole number, got {value!r}")
    return value


def load_rule(path: Path = RULE) -> FastRule:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise RuleError(f"{path}: cannot read: {error}") from error
    if not isinstance(doc, dict):
        raise RuleError(f"{path}: must be a mapping")
    rule_id = doc.get("id")
    if not isinstance(rule_id, str) or not rule_id:
        raise RuleError(f"{path}: needs an 'id'")
    age = _positive_int(doc.get("younger_than_days"), "younger_than_days", path)
    any_of = doc.get("any_of")
    if not isinstance(any_of, dict) or not any_of:
        raise RuleError(f"{path}: needs 'any_of' with at least one threshold")
    unknown = set(any_of) - set(MEASURES)
    if unknown:
        raise RuleError(f"{path}: unknown measures {sorted(unknown)} (known: {MEASURES})")
    thresholds = {m: _positive_int(v, f"any_of.{m}", path) for m, v in any_of.items()}
    return FastRule(id=rule_id, younger_than_days=age, any_of=thresholds)


def fast_from_zero(channel: Channel, today: date, rule: FastRule | None = None) -> Pass | None:
    """The rule's verdict on `channel` as of `today`: which thresholds it reached, or None."""
    rule = rule or load_rule()
    age = (today - channel.created).days
    if age < 0 or age >= rule.younger_than_days:
        return None
    reached = {"subscribers": channel.subscribers, "views": channel.views}
    met = tuple(
        m
        for m, threshold in rule.any_of.items()
        if (value := reached[m]) is not None and value >= threshold
    )
    return Pass(rule=rule.id, met=met, age_days=age) if met else None
