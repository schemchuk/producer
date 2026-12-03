"""The monetization gate: the cases of spec F7 and criterion 5."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from producer import gate
from producer.bot import Store, send_proposal
from test_bot import FakeChat

NOW = datetime(2027, 3, 1, 9, 0, tzinfo=UTC)


def _channels(data: Path, *items: dict[str, Any]) -> None:
    path = data / gate.CHANNELS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"channels": list(items)}), encoding="utf-8")


def _income(values: list[float], first: str = "2027-01") -> dict[str, float]:
    year, month = int(first[:4]), int(first[5:])
    out = {}
    for value in values:
        out[f"{year:04d}-{month:02d}"] = value
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def _proposal(data: Path, proposal_id: str, status: str = "open") -> None:
    store = Store(data)
    send_proposal(FakeChat(), store, proposal_id, "page", NOW)
    with store.edit() as items:
        items[proposal_id].status = status


def _paid(cid: str, income: list[float] | None = None) -> dict[str, Any]:
    return {"id": cid, "partner_since": "2027-01-01", "income": _income(income or [10, 10, 10])}


def test_no_channels_yet_the_gate_is_open(tmp_path: Path) -> None:
    verdict = gate.check(tmp_path)
    assert verdict.open and verdict.reasons == ()


def test_previous_channel_without_ad_revenue_closes_it(tmp_path: Path) -> None:
    _channels(tmp_path, {"id": "channel-one", "income": _income([0, 0])})
    verdict = gate.check(tmp_path)
    assert not verdict.open
    assert verdict.reasons == ("channel-one is not monetized yet (no ad revenue)",)


def test_a_channel_he_said_yes_to_counts_before_it_has_records(tmp_path: Path) -> None:
    _proposal(tmp_path, "channel-one", "так")
    verdict = gate.check(tmp_path)
    assert not verdict.open
    assert "channel-one is not monetized yet" in verdict.reasons[0]


def test_an_open_proposal_waits_for_his_answer(tmp_path: Path) -> None:
    _proposal(tmp_path, "channel-one")
    assert gate.check(tmp_path).reasons == ("proposal channel-one waits for his answer",)


def test_a_no_and_other_questions_do_not_count(tmp_path: Path) -> None:
    _proposal(tmp_path, "channel-one", "ні")
    _proposal(tmp_path, "buy-music", "так")
    assert gate.check(tmp_path).open


def test_monetized_previous_channel_opens_it(tmp_path: Path) -> None:
    _channels(tmp_path, _paid("channel-one"))
    verdict = gate.check(tmp_path)
    assert verdict.open
    assert verdict.channels[0].monetized


def test_lost_partner_status_is_fallen(tmp_path: Path) -> None:
    lost = {**_paid("channel-one"), "partner_lost": "2027-02-10"}
    _channels(tmp_path, lost, _paid("channel-two"))
    verdict = gate.check(tmp_path)
    assert not verdict.open
    assert verdict.reasons == ("channel-one lost partner status on 2027-02-10",)


def test_three_months_below_half_of_the_best_period_is_fallen(tmp_path: Path) -> None:
    _channels(tmp_path, _paid("channel-one", [100, 100, 100, 40, 40, 40]), _paid("channel-two"))
    verdict = gate.check(tmp_path)
    assert not verdict.open
    assert verdict.reasons[0].startswith("channel-one earned below 50.00 EUR a month")


def test_two_months_below_is_not_fallen_yet(tmp_path: Path) -> None:
    _channels(tmp_path, _paid("channel-one", [100, 100, 100, 60, 40, 40]), _paid("channel-two"))
    assert gate.check(tmp_path).open


def test_a_month_without_a_record_counts_as_zero(tmp_path: Path) -> None:
    income = _income([100, 100, 100]) | {"2027-07": 30.0}  # April to June missing: 0
    _channels(tmp_path, {"id": "channel-one", "partner_since": "2027-01-01", "income": income})
    reasons = gate.check(tmp_path).reasons
    assert len(reasons) == 1 and "up to 2027-07" in reasons[0]


def test_views_alone_do_not_count(tmp_path: Path) -> None:
    _channels(tmp_path, {"id": "channel-one", "views": 5_000_000})
    assert not gate.check(tmp_path).open


def test_bad_records_fail_clearly(tmp_path: Path) -> None:
    _channels(tmp_path, {"id": "channel-one", "income": {"March": 10}})
    with pytest.raises(gate.GateError, match="'income' maps"):
        gate.check(tmp_path)
    _channels(tmp_path, {"id": "channel-one", "partner_since": "soon"})
    with pytest.raises(gate.GateError, match="partner_since must be a date"):
        gate.check(tmp_path)


def test_rules_file_holds_the_spec_values() -> None:
    assert gate.load_rules() == gate.Rules(window=3, share=0.5, months_below=3)
