from datetime import date

from producer import money, numbers

TODAY = date(2026, 12, 17)


def video(day: str, views: int, fmt: str = "short", minutes: float | None = None) -> numbers.Video:
    return numbers.Video(
        "hivewood", f"v{day}{views}", "e", None, f"{day}T18:00:00Z", views, None, "ok",
        format=fmt, watch_minutes=minutes,
    )  # fmt: skip


def test_the_real_file_has_the_2027_rule() -> None:
    rules = money.load()
    rule = rules.entry(date(2027, 2, 1))
    assert (rule.watch_hours, rule.shorts_views, rule.subscribers) == (8000, 20_000_000, 1000)
    assert rules.entry(date(2027, 1, 31)).watch_hours == 4000
    assert rules.shorts_revenue_views == 10_000_000


def test_a_channel_is_measured_by_the_rule_it_would_apply_under() -> None:
    d = money.distance("hivewood", [video("2026-12-10", 1000)], TODAY)
    assert d.entry.since == date(2027, 2, 1)


def test_shorts_count_only_the_last_90_days_and_long_videos_only_hours() -> None:
    items = [
        video("2026-12-10", 1000),
        video("2026-08-01", 5000),  # older than 90 days
        video("2026-12-13", 300, "long", minutes=600),
    ]
    d = money.distance("hivewood", items, TODAY)
    assert d.shorts_views_90d == 1000
    assert d.watch_hours_365d == 10


def test_a_slow_pace_never_gets_there() -> None:
    d = money.distance("hivewood", [video("2026-12-10", 28_000)], TODAY)
    assert d.shorts_per_day == 1000
    assert d.shorts_days() is None
    assert "ніколи" in "\n".join(money.lines(d, today=TODAY))


def test_a_fast_pace_says_when() -> None:
    d = money.distance("hivewood", [video("2026-12-10", 28 * 300_000)], TODAY)
    assert d.shorts_days() is not None
    assert "дн. за цього темпу" in money.lines(d, today=TODAY)[1]


def test_the_block_names_every_project() -> None:
    out = money.block([video("2026-12-10", 10)], ["hivewood"], TODAY)
    assert out[0] == "Відстань до грошей:"
    assert out[1].startswith("hivewood:")
