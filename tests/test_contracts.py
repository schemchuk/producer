import copy
import json
from pathlib import Path
from typing import Any

import pytest

from producer import contracts

SAMPLE = Path(__file__).parent / "samples" / "findings.v1.json"


def _sample() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(SAMPLE.read_text(encoding="utf-8"))
    return doc


def _fails(doc: Any, match: str) -> None:
    with pytest.raises(contracts.ContractError, match=match):
        contracts.validate(doc, "findings")


def test_known_majors() -> None:
    assert contracts.known("findings") == [1]


def test_sample_passes() -> None:
    doc = contracts.load(SAMPLE, "findings")
    assert doc["findings"][0]["target"]["shot_id"] == "s2"


@pytest.mark.parametrize("video_id", ["-abc_DEF123", "_abc-DEF123"])
def test_video_id_may_start_with_dash_or_underscore(video_id: str) -> None:
    doc = _sample()
    doc["findings"][0]["source"]["video_id"] = video_id
    contracts.validate(doc, "findings")


def test_line_text_fails() -> None:
    doc = _sample()
    doc["findings"][0]["target"]["line_text"] = "a line of the script"
    _fails(doc, "line_text")
    doc = _sample()
    doc["findings"][0]["line"] = "a line of the script"
    _fails(doc, "'line'")


def test_missing_source_fails() -> None:
    doc = _sample()
    del doc["findings"][0]["source"]
    _fails(doc, "'source' is a required property")
    doc = _sample()
    del doc["findings"][0]["source"]["video_id"]
    _fails(doc, "'video_id' is a required property")


def test_unknown_major_fails() -> None:
    doc = _sample()
    doc["contract"] = "findings/v2"
    _fails(doc, r"unknown major v2 \(known: v1\)")


@pytest.mark.parametrize("contract", [None, "findings", "stats/v1", "findings/v0"])
def test_bad_contract_field_fails(contract: Any) -> None:
    doc = _sample()
    doc["contract"] = contract
    _fails(doc, r"field 'contract' must be 'findings/v<major>\[.<minor>\]'")


@pytest.mark.parametrize(
    ("where", "value"),
    [("confidence", "certain"), ("hypothesis", ""), ("rule", "has space")],
)
def test_bad_values_fail(where: str, value: str) -> None:
    doc = copy.deepcopy(_sample())
    doc["findings"][0][where] = value
    _fails(doc, where)


def test_not_an_object_fails() -> None:
    _fails([], "must be a JSON object")


def test_unreadable_file_fails(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(contracts.ContractError, match="cannot read JSON"):
        contracts.load(bad, "findings")


def test_bad_made_at_fails() -> None:
    doc = _sample()
    doc["made_at"] = "2026-12-10 07:00"
    _fails(doc, "is not a 'date-time'")


def test_line_only_target_passes() -> None:
    doc = _sample()
    doc["findings"][0]["target"] = {"line_id": "l3"}
    contracts.validate(doc, "findings")


def test_target_without_any_id_fails() -> None:
    doc = _sample()
    doc["findings"][0]["target"] = {}
    _fails(doc, "target")
