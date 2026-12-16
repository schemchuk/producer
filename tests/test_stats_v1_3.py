"""Contract `stats/v1.3` (T43): v1.2 plus the format of the video and its minutes watched."""

import json
from pathlib import Path
from typing import Any

import pytest

from producer import contracts

SAMPLE = Path(__file__).parent / "samples" / "stats.v1.3.json"


def _sample() -> dict[str, Any]:
    return contracts.load(SAMPLE, "stats")


def test_long_sample_passes_with_its_watch_minutes() -> None:
    doc = _sample()
    assert doc["format"] == "long" and doc["totals"]["watch_minutes"] == 2415.5


def test_format_and_watch_minutes_are_optional() -> None:
    doc = _sample()
    del doc["format"], doc["totals"]["watch_minutes"]
    contracts.validate(doc, "stats")


def test_unknown_format_fails() -> None:
    doc = _sample()
    doc["format"] = "medium"
    with pytest.raises(contracts.ContractError, match="stats/v1.3"):
        contracts.validate(doc, "stats")


def test_v1_2_file_cannot_carry_format_or_watch_minutes() -> None:
    for change in ({"format": "long"}, {"watch_minutes": 1.0}):
        doc = json.loads(SAMPLE.read_text(encoding="utf-8"))
        doc["contract"] = "stats/v1.2"
        doc.pop("format")
        doc["totals"].pop("watch_minutes")
        if "format" in change:
            doc["format"] = "long"
        else:
            doc["totals"]["watch_minutes"] = 1.0
        with pytest.raises(contracts.ContractError, match="stats/v1.2"):
            contracts.validate(doc, "stats")
