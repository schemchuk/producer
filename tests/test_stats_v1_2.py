"""Contract `stats/v1.2` (T29): v1.1 plus the source of the totals."""

import json
from pathlib import Path
from typing import Any

import pytest

from producer import contracts

SAMPLES = Path(__file__).parent / "samples"
SAMPLE = SAMPLES / "stats.v1.2.json"


def _sample() -> dict[str, Any]:
    return contracts.load(SAMPLE, "stats")


def _public() -> dict[str, Any]:
    doc = _sample()
    doc["totals"] = {
        "views": 6358,
        "engaged_views": None,
        "average_view_percentage": None,
        "average_view_duration_s": None,
        "likes": 40,
        "comments": 3,
        "source": "public",
    }
    doc["retention"] = {"status": "not_enough_data"}
    doc.pop("traffic")
    return doc


def test_sample_passes_with_its_source() -> None:
    assert _sample()["totals"]["source"] == "analytics"


def test_public_counters_file_passes() -> None:
    contracts.validate(_public(), "stats")


def test_source_is_optional() -> None:
    doc = _sample()
    del doc["totals"]["source"]
    contracts.validate(doc, "stats")


def test_unknown_source_fails() -> None:
    doc = _sample()
    doc["totals"]["source"] = "estimate"
    with pytest.raises(contracts.ContractError, match="stats/v1.2"):
        contracts.validate(doc, "stats")


def test_v1_1_file_cannot_carry_source_or_null_engaged_views() -> None:
    doc = _public()
    doc["contract"] = "stats/v1.1"
    with pytest.raises(contracts.ContractError, match="stats/v1.1"):
        contracts.validate(doc, "stats")


def test_engaged_views_is_never_zero_in_place_of_nothing() -> None:
    doc = _sample()
    doc["totals"]["engaged_views"] = -1
    with pytest.raises(contracts.ContractError, match="stats/v1.2"):
        contracts.validate(doc, "stats")


def test_v1_2_keeps_what_v1_1_requires() -> None:
    v11 = json.loads((contracts.SCHEMA_DIR / "stats.v1.1.json").read_text(encoding="utf-8"))
    v12 = json.loads((contracts.SCHEMA_DIR / "stats.v1.2.json").read_text(encoding="utf-8"))
    assert v12["required"] == v11["required"]
    assert v12["$defs"] == v11["$defs"]
