import copy
import json
from pathlib import Path
from typing import Any

import pytest

from producer import contracts

SAMPLE = Path(__file__).parent / "samples" / "card.v1.json"


def _sample() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads(SAMPLE.read_text(encoding="utf-8"))
    return doc


def test_sample_card_passes() -> None:
    doc = contracts.load(SAMPLE, "card")
    assert doc["rule"]["id"] == "fast-from-zero"


def test_number_without_source_fails() -> None:
    doc = _sample()
    del doc["numbers"]["views"]["source"]
    with pytest.raises(contracts.ContractError, match="'source' is a required property"):
        contracts.validate(doc, "card")


def test_bare_number_fails() -> None:
    doc = _sample()
    doc["numbers"]["views"] = 2_400_000
    with pytest.raises(contracts.ContractError, match="numbers/views"):
        contracts.validate(doc, "card")


def test_source_off_the_list_fails() -> None:
    doc = copy.deepcopy(_sample())
    doc["numbers"]["subscribers"]["source"] = "socialblade"
    with pytest.raises(contracts.ContractError, match="numbers/subscribers: source 'socialblade'"):
        contracts.validate(doc, "card")
    doc = _sample()
    doc["channel"]["created"]["source"] = "a-scraper"
    with pytest.raises(contracts.ContractError, match="channel/created"):
        contracts.validate(doc, "card")


def test_hidden_subscribers_may_be_absent() -> None:
    doc = _sample()
    del doc["numbers"]["subscribers"]
    del doc["numbers"]["subscribers_per_day"]
    doc["rule"]["met"] = ["views"]
    contracts.validate(doc, "card")


def test_rule_must_name_what_was_met() -> None:
    doc = _sample()
    doc["rule"]["met"] = []
    with pytest.raises(contracts.ContractError, match="rule/met"):
        contracts.validate(doc, "card")
