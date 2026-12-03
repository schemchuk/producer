from datetime import date, timedelta
from pathlib import Path

import pytest

from producer import market

TODAY = date(2026, 12, 3)
RULE = market.load_rule()


def _channel(age_days: int, subscribers: int | None, views: int) -> market.Channel:
    return market.Channel(
        created=TODAY - timedelta(days=age_days), subscribers=subscribers, views=views
    )


def test_rule_file_matches_the_spec() -> None:
    # spec F1: younger than 6 months, 10k subscribers or 1M views
    assert RULE.younger_than_days == 183
    assert RULE.any_of == {"subscribers": 10_000, "views": 1_000_000}


def test_young_channel_with_subscribers_passes() -> None:
    hit = market.fast_from_zero(_channel(30, 10_000, 5), TODAY, RULE)
    assert hit == market.Pass(rule="fast-from-zero", met=("subscribers",), age_days=30)


def test_young_channel_with_views_passes_even_with_hidden_subscribers() -> None:
    hit = market.fast_from_zero(_channel(100, None, 1_000_000), TODAY, RULE)
    assert hit is not None and hit.met == ("views",)


def test_both_thresholds_are_named() -> None:
    hit = market.fast_from_zero(_channel(10, 50_000, 3_000_000), TODAY, RULE)
    assert hit is not None and hit.met == ("subscribers", "views")


@pytest.mark.parametrize(
    ("age", "subscribers", "views"),
    [
        (183, 50_000, 3_000_000),  # six months old: too old
        (400, 1_000_000, 90_000_000),  # an old big channel
        (30, 9_999, 999_999),  # young but small
        (30, None, 999_999),  # hidden count does not count as reached
        (-1, 50_000, 3_000_000),  # a creation date after today is not trusted
    ],
)
def test_misses(age: int, subscribers: int | None, views: int) -> None:
    assert market.fast_from_zero(_channel(age, subscribers, views), TODAY, RULE) is None


def test_age_edge() -> None:
    assert market.fast_from_zero(_channel(182, 10_000, 0), TODAY, RULE) is not None


@pytest.mark.parametrize(
    ("body", "match"),
    [
        ("id: x\nyounger_than_days: 0\nany_of: {views: 1}\n", "younger_than_days"),
        ("id: x\nyounger_than_days: 10\nany_of: {}\n", "at least one threshold"),
        ("id: x\nyounger_than_days: 10\nany_of: {likes: 5}\n", "unknown measures"),
        ("id: x\nyounger_than_days: 10\nany_of: {views: -5}\n", "any_of.views"),
        ("younger_than_days: 10\nany_of: {views: 5}\n", "needs an 'id'"),
    ],
)
def test_bad_rule_fails_clearly(tmp_path: Path, body: str, match: str) -> None:
    path = tmp_path / "rule.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(market.RuleError, match=match):
        market.load_rule(path)
