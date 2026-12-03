from pathlib import Path
from typing import Any

import pytest

from producer import contracts

SAMPLE = Path(__file__).parent / "samples" / "stats.v1.json"


def _sample() -> dict[str, Any]:
    return contracts.load(SAMPLE, "stats")


def _fails(doc: Any, match: str) -> None:
    with pytest.raises(contracts.ContractError, match=match):
        contracts.validate(doc, "stats")


def test_known_majors() -> None:
    assert contracts.known("stats") == [1]


def test_sample_passes() -> None:
    doc = _sample()
    assert doc["retention"]["points"][1]["audienceWatchRatio"] == 0.71
    assert [s["id"] for s in doc["timeline"]] == ["l0", "l1", "l2"]


def test_plan_id_may_be_set() -> None:
    doc = _sample()
    doc["plan_id"] = "plan-001"
    doc["timeline"].append({"kind": "shot", "id": "s1", "start_s": 0, "end_s": 6.1})
    contracts.validate(doc, "stats")


def test_not_enough_data_passes_without_points() -> None:
    doc = _sample()
    doc["retention"] = {"status": "not_enough_data"}
    doc["totals"].update(views=3, engaged_views=1)
    doc["totals"].update(average_view_percentage=None, average_view_duration_s=None)
    contracts.validate(doc, "stats")


def test_not_enough_data_cannot_carry_points() -> None:
    doc = _sample()
    doc["retention"]["status"] = "not_enough_data"
    _fails(doc, "retention")


def test_ok_needs_points() -> None:
    doc = _sample()
    doc["retention"] = {"status": "ok", "points": []}
    _fails(doc, "retention")


def test_line_text_fails() -> None:
    doc = _sample()
    doc["timeline"][0]["text"] = "a line of the script"
    _fails(doc, "text")


@pytest.mark.parametrize("field", ["video_id", "episode_id", "plan_id", "retention", "timeline"])
def test_missing_field_fails(field: str) -> None:
    doc = _sample()
    del doc[field]
    _fails(doc, f"'{field}' is a required property")


def test_unknown_major_fails() -> None:
    doc = _sample()
    doc["contract"] = "stats/v2"
    _fails(doc, r"unknown major v2 \(known: v1\)")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("made_at", "yesterday"),
        ("published_at", "2026-12-02 17:00"),
        ("made_at", "2026-13-01T00:00:00Z"),
    ],
)
def test_bad_date_time_fails(field: str, value: str) -> None:
    doc = _sample()
    doc[field] = value
    _fails(doc, "is not a 'date-time'")


def test_bad_date_fails() -> None:
    doc = _sample()
    doc["period"]["end"] = "2026-12-32"
    _fails(doc, "is not a 'date'")


def test_period_backwards_fails() -> None:
    doc = _sample()
    doc["period"] = {"start": "2026-12-09", "end": "2026-12-02"}
    _fails(doc, "period: start 2026-12-09 is after end 2026-12-02")


def test_segment_backwards_fails() -> None:
    doc = _sample()
    doc["timeline"][1]["end_s"] = 2.0
    _fails(doc, "timeline/1: end_s 2.0 is not after start_s 2.65")


def test_segment_past_the_end_fails() -> None:
    doc = _sample()
    doc["timeline"][2]["end_s"] = 12.5
    _fails(doc, "timeline/2: end_s 12.5 is past duration_s 12.0")


def test_points_out_of_order_fail() -> None:
    doc = _sample()
    points = doc["retention"]["points"]
    points[1], points[2] = points[2], points[1]
    _fails(doc, r"retention/points/2: elapsedVideoTimeRatio is not rising")


@pytest.mark.parametrize(
    ("where", "value"),
    [
        (("totals", "views"), -1),
        (("totals", "views"), 1.5),
        (("totals", "average_view_percentage"), -3),
        (("duration_s",), 0),
    ],
)
def test_bad_numbers_fail(where: tuple[str, ...], value: Any) -> None:
    doc = _sample()
    target = doc
    for key in where[:-1]:
        target = target[key]
    target[where[-1]] = value
    _fails(doc, where[-1])


def test_rewatch_above_one_passes() -> None:
    doc = _sample()
    doc["retention"]["points"][0]["audienceWatchRatio"] = 1.4
    doc["totals"]["average_view_percentage"] = 132.0
    contracts.validate(doc, "stats")
