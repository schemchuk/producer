"""Contract `stats/v1.1` (T20): v1 plus the optional numbers growth needs."""

import json
from pathlib import Path
from typing import Any

import pytest

from producer import contracts

SAMPLES = Path(__file__).parent / "samples"
SAMPLE = SAMPLES / "stats.v1.1.json"
SCHEMA = contracts.SCHEMA_DIR


def _sample() -> dict[str, Any]:
    return contracts.load(SAMPLE, "stats")


def _fails(doc: Any, match: str) -> None:
    with pytest.raises(contracts.ContractError, match=match):
        contracts.validate(doc, "stats")


def test_known_versions() -> None:
    assert contracts.known("stats") == [1]
    assert contracts.minors("stats", 1) == [0, 1, 2, 3]


def test_v1_1_sample_passes() -> None:
    doc = _sample()
    assert doc["traffic"]["SHORTS"] == 1702
    assert doc["totals"]["subscribers_gained"] == 4


def test_v1_sample_still_passes() -> None:
    contracts.load(SAMPLES / "stats.v1.json", "stats")


def test_new_fields_are_optional() -> None:
    doc = _sample()
    for key in ("likes", "comments", "shares", "subscribers_gained"):
        del doc["totals"][key]
    del doc["traffic"], doc["packaging"]
    contracts.validate(doc, "stats")


def test_v1_file_cannot_carry_new_fields() -> None:
    doc = _sample()
    doc["contract"] = "stats/v1"
    _fails(doc, r"stats/v1: .*Additional properties")


def test_unknown_minor_fails() -> None:
    doc = _sample()
    doc["contract"] = "stats/v1.4"
    _fails(doc, r"unknown minor v1.4 \(known: v1.0, v1.1, v1.2, v1.3\)")


@pytest.mark.parametrize("contract", ["stats/v1.0", "stats/v1.", "stats/v1.1.1"])
def test_malformed_version_fails(contract: str) -> None:
    doc = _sample()
    doc["contract"] = contract
    _fails(doc, "must be 'stats/v<major>\\[.<minor>\\]'")


def test_checks_of_v1_still_apply() -> None:
    doc = _sample()
    doc["period"] = {"start": "2026-12-09", "end": "2026-12-02"}
    _fails(doc, "stats/v1.1: period: start 2026-12-09 is after end 2026-12-02")


@pytest.mark.parametrize(
    ("where", "value"),
    [
        (("totals", "likes"), -1),
        (("totals", "shares"), 2.5),
        (("traffic", "SHORTS"), -3),
        (("traffic", "shorts feed"), 3),
        (("packaging", "title_version"), "a title with spaces"),
    ],
)
def test_bad_new_values_fail(where: tuple[str, str], value: Any) -> None:
    doc = _sample()
    doc[where[0]][where[1]] = value
    _fails(doc, "stats/v1.1")


def test_title_text_cannot_ride_in_packaging() -> None:
    doc = _sample()
    doc["packaging"]["title"] = "Wie die Biene lehrt"
    _fails(doc, "Additional properties")


def test_v1_1_is_v1_plus_optional_fields() -> None:
    """The minor may only add optional fields; everything of v1 stays as it was."""
    v1 = json.loads((SCHEMA / "stats.v1.json").read_text(encoding="utf-8"))
    v11 = json.loads((SCHEMA / "stats.v1.1.json").read_text(encoding="utf-8"))
    assert v11["required"] == v1["required"]
    assert v11["$defs"] == v1["$defs"]
    added = set(v11["properties"]) - set(v1["properties"])
    assert added == {"traffic", "packaging"}
    for key, spec in v1["properties"].items():
        if key in ("contract", "published_at", "totals"):
            continue
        assert v11["properties"][key] == spec, key
    totals_v1, totals_v11 = v1["properties"]["totals"], v11["properties"]["totals"]
    assert totals_v11["required"] == totals_v1["required"]
    for key, spec in totals_v1["properties"].items():
        assert totals_v11["properties"][key] == spec, key
    published = {k: v for k, v in v11["properties"]["published_at"].items() if k != "description"}
    assert published == {
        k: v for k, v in v1["properties"]["published_at"].items() if k != "description"
    }


@pytest.mark.parametrize("video_id", ["-1V_tyNcMS0", "_abcDEF1234", "YzBkemoIBGM"])
def test_youtube_video_ids_may_begin_with_dash_or_underscore(video_id: str) -> None:
    doc = _sample()
    doc["video_id"] = video_id
    contracts.validate(doc, "stats")


def test_episode_id_still_cannot_begin_with_dash() -> None:
    doc = _sample()
    doc["episode_id"] = "-001"
    _fails(doc, "episode_id")
