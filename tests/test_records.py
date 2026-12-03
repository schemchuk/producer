"""Monthly records (T15, spec F11): per project and all projects together (AC10)."""

from pathlib import Path

import pytest

from producer import bot, gate, records

KNOWN = ("hivewood", "beekeeper", "channel-wild-tales")


def test_a_month_holds_costs_income_and_production_time(tmp_path: Path) -> None:
    m = records.record(tmp_path, "channel-wild-tales", "2027-02", KNOWN, {"elevenlabs": 22})
    assert m.income is None and m.cost == 22.0
    m = records.record(
        tmp_path, "channel-wild-tales", "2027-02", KNOWN, {"kling": 10.5}, income=3.2, minutes=340
    )
    assert m.costs == {"elevenlabs": 22.0, "kling": 10.5}
    assert (m.cost, m.income, m.minutes, m.net) == (32.5, 3.2, 340, -29.3)
    again = records.load(tmp_path, "channel-wild-tales")["2027-02"]
    assert again == m


def test_records_sum_per_project_and_in_total(tmp_path: Path) -> None:
    records.record(tmp_path, "channel-wild-tales", "2027-02", KNOWN, {"kling": 10}, 4.0, 300)
    records.record(tmp_path, "channel-wild-tales", "2027-03", KNOWN, {"kling": 12}, 9.5, 200)
    records.record(tmp_path, "hivewood", "2027-03", KNOWN, {"elevenlabs": 22}, minutes=120)
    records.record(tmp_path, records.SHARED, "2027-03", KNOWN, {"claude": 90})
    names = records.projects(tmp_path, KNOWN)
    assert names == ["beekeeper", "channel-wild-tales", "hivewood", "studio"]

    per, every = records.overview(tmp_path, names)
    assert per["channel-wild-tales"] == records.Total(22.0, 13.5, 500)
    assert per["beekeeper"] == records.Total(0.0, 0.0, 0)
    assert every == records.Total(134.0, 13.5, 620)
    assert every.net == -120.5

    per, every = records.overview(tmp_path, names, "2027-03")
    assert per["channel-wild-tales"] == records.Total(12.0, 9.5, 200)
    assert every == records.Total(124.0, 9.5, 320)


@pytest.mark.parametrize(
    ("project", "month", "costs", "match"),
    [
        ("nobody", "2027-02", {"x": 1.0}, "unknown project"),
        ("hivewood", "2027-13", {"x": 1.0}, "YYYY-MM"),
        ("hivewood", "2027-02", {"x": -1.0}, "0 or more"),
        ("hivewood", "2027-02", {"Big Tool": 1.0}, "cost name"),
        ("hivewood", "2027-02", None, "nothing to record"),
    ],
)
def test_wrong_records_are_refused(
    tmp_path: Path, project: str, month: str, costs: dict[str, float] | None, match: str
) -> None:
    with pytest.raises(records.RecordsError, match=match):
        records.record(tmp_path, project, month, KNOWN, costs)
    assert not (tmp_path / records.MONEY).exists()


def test_the_gate_reads_income_from_the_records(tmp_path: Path) -> None:
    ch = "channel-wild-tales"
    with bot.Store(tmp_path).edit() as items:
        items[ch] = bot.Proposal(ch, "page", 1, "2027-01-05T09:00:00Z", bot.YES)
    (tmp_path / "records" / "channels.yaml").write_text(
        f"channels:\n  - id: {ch}\n    partner_since: 2027-02-01\n", encoding="utf-8"
    )
    for month, eur in [("2027-02", 100), ("2027-03", 100), ("2027-04", 100)]:
        records.record(tmp_path, ch, month, KNOWN, income=eur)
    assert gate.check(tmp_path).open
    for month in ("2027-05", "2027-06", "2027-07"):
        records.record(tmp_path, ch, month, KNOWN, income=10)
    verdict = gate.check(tmp_path)
    assert not verdict.open and "earned below 50.00 EUR" in verdict.reasons[0]
    records.record(tmp_path, ch, "2027-08", KNOWN, {"kling": 5})  # costs only: income unknown
    assert records.income(tmp_path, ch)["2027-07"] == 10 and "2027-08" not in records.income(
        tmp_path, ch
    )
