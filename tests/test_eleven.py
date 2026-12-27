import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from producer import eleven

END = datetime(2027, 1, 10, 6, 54, 26, tzinfo=UTC)


def fake(used: float = 1000, limit: float = 40000) -> eleven.Fetch:
    def fetch(path: str) -> dict[str, Any]:
        if path.startswith("user/subscription"):
            return {
                "tier": "starter", "character_count": used, "character_limit": limit,
                "next_character_count_reset_unix": int(END.timestamp()),
            }  # fmt: skip
        assert "breakdown_type=product_type" in path
        return {"time": [1], "usage": {"Music": [600.0], "Sound Effects": [400.0], "Flows": [0]}}

    return fetch


def sidecar(folder: Path, name: str, credits: float, date: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.gen.json").write_text(json.dumps({"date": date, "credits": credits}))


def settings(tmp: Path) -> eleven.Settings:
    return eleven.Settings(
        tmp / ".env", tmp / "ledger.json", 10.0,
        (eleven.Share("history-en", 60, tmp / "history", True),
         eleven.Share("hivewood", 30, tmp / "hivewood")),
    )  # fmt: skip


def test_the_real_config_puts_history_first() -> None:
    s = eleven.load()
    first = [p.name for p in s.projects if p.first]
    assert first == ["history-en"]
    shares = {p.name: p.share for p in s.projects}
    assert shares == {"history-en": 40, "hivewood": 50}  # T53, his word 2026-12-27
    assert sum(shares.values()) + s.reserve <= 100


def test_shares_over_100_are_refused(tmp_path: Path) -> None:
    cfg = tmp_path / "e.toml"
    cfg.write_text('key="k"\nledger="l"\nreserve=20\n[[project]]\nname="a"\nshare=90\nroot="r"\n')
    with pytest.raises(eleven.ElevenError, match="more than 100"):
        eleven.load(cfg)


def test_period_and_products_come_from_the_account() -> None:
    acc = eleven.account(fake())
    assert acc.period_end == END
    assert acc.period_start == datetime(2026, 12, 10, 6, 54, 26, tzinfo=UTC)
    assert acc.by_product == {"Music": 600.0, "Sound Effects": 400.0}


def test_each_project_counts_its_sidecars_in_the_period(tmp_path: Path) -> None:
    sidecar(tmp_path / "history" / "a", "bed", 300, "2026-12-18T10:00:00+00:00")
    sidecar(tmp_path / "history" / "b", "hit", 200, "2026-12-19T10:00:00Z")
    sidecar(tmp_path / "history", "old", 999, "2026-11-01T10:00:00+00:00")  # earlier period
    sidecar(tmp_path / "hivewood" / "node_modules", "x", 999, "2026-12-18T10:00:00+00:00")
    sidecar(tmp_path / "hivewood", "door", 100, "2026-12-18T10:00:00+00:00")
    rep = eleven.report(settings(tmp_path), eleven.account(fake()))
    lines = {line.name: line for line in rep.lines}
    assert (lines["history-en"].used, lines["history-en"].calls) == (500, 2)
    assert (lines["hivewood"].used, lines["hivewood"].calls) == (100, 1)
    assert rep.not_by_project == 400
    assert lines["history-en"].left == 24000 - 500 + 4000  # own quota left + the reserve
    assert lines["hivewood"].left == 12000 - 100


def test_history_past_its_quota_eats_the_reserve_hivewood_never(tmp_path: Path) -> None:
    sidecar(tmp_path / "history", "long", 25000, "2026-12-18T10:00:00+00:00")
    sidecar(tmp_path / "hivewood", "much", 13000, "2026-12-18T10:00:00+00:00")
    rep = eleven.report(settings(tmp_path), eleven.account(fake(used=38000)))
    lines = {line.name: line for line in rep.lines}
    assert rep.reserve_left == 3000
    assert lines["history-en"].left == 3000
    assert lines["hivewood"].left == 0
    assert any("past 80%" in t for t in eleven.text(rep))


def test_the_quota_file_names_each_root(tmp_path: Path) -> None:
    s = settings(tmp_path)
    rep = eleven.report(s, eleven.account(fake()))
    eleven.write(s.ledger, eleven.ledger(rep, s, END))
    doc = json.loads(s.ledger.read_text())
    assert doc["contract"] == "eleven-quota/v1"
    assert doc["projects"]["hivewood"]["root"] == str(tmp_path / "hivewood")
    assert doc["account_left"] == 39000


def test_the_key_is_read_and_a_missing_one_fails_clearly(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("OTHER=1\nELEVENLABS_API_KEY='abc'\n")
    assert eleven.read_key(env) == "abc"
    env.write_text("OTHER=1\n")
    with pytest.raises(eleven.ElevenError, match="not in"):
        eleven.read_key(env)


def test_an_api_failure_keeps_the_old_quota_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from producer import cli

    s = settings(tmp_path)
    s.ledger.write_text('{"old": true}')
    monkeypatch.setattr(eleven, "load", lambda: s)

    def broken(path: str) -> dict[str, Any]:
        raise eleven.ElevenError("ElevenLabs is not reachable: down")

    assert cli._eleven(True, broken) == 1
    assert json.loads(s.ledger.read_text()) == {"old": True}
    assert "kept as it was" in capsys.readouterr().err
