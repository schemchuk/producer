import copy
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from producer import config, numbers
from producer.cli import main

SAMPLE = Path(__file__).parent / "samples" / "stats.v1.json"

CONFIG = """
[data]
path = "{data}"

[[project]]
name = "sample-project"
kind = "his"
stats = "{stats}"

[[project]]
name = "later"
kind = "his"
"""


def _doc(video_id: str, episode_id: str, plan_id: str | None = None) -> dict[str, Any]:
    doc: dict[str, Any] = copy.deepcopy(json.loads(SAMPLE.read_text(encoding="utf-8")))
    doc["video_id"] = video_id
    doc["episode_id"] = episode_id
    doc["plan_id"] = plan_id
    return doc


def _write(folder: Path, doc: dict[str, Any], name: str | None = None) -> Path:
    path = folder / f"{name or doc['video_id']}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


@pytest.fixture
def setup(tmp_path: Path) -> tuple[config.Config, Path]:
    """Three videos: two of episode ep001 (one from plan p1), one of ep002."""
    data, stats = tmp_path / "data", tmp_path / "stats"
    data.mkdir()
    stats.mkdir()
    _write(stats, _doc("vid0000000A", "ep001"))
    _write(stats, _doc("vid0000000B", "ep001", "p1"))
    no_curve = _doc("vid0000000C", "ep002")
    no_curve["retention"] = {"status": "not_enough_data"}
    no_curve["totals"]["average_view_percentage"] = None
    _write(stats, no_curve)
    text = CONFIG.format(data=data, stats=stats)
    (tmp_path / "projects.toml").write_text(text, encoding="utf-8")
    return config.parse(text, repo_root=tmp_path / "repo"), stats


def test_three_videos_are_read_and_joined_by_id(setup: tuple[config.Config, Path]) -> None:
    cfg, _ = setup
    report = numbers.refresh(cfg)
    assert sorted(report.read["sample-project"]) == ["vid0000000A", "vid0000000B", "vid0000000C"]
    assert report.skipped == []
    assert report.no_export == ["later"]
    cached = numbers.videos(cfg, "sample-project")
    episodes = numbers.by_episode(cached)
    assert {k: [v.video_id for v in vs] for k, vs in episodes.items()} == {
        ("sample-project", "ep001"): ["vid0000000A", "vid0000000B"],
        ("sample-project", "ep002"): ["vid0000000C"],
    }
    assert {k: [v.video_id for v in vs] for k, vs in numbers.by_plan(cached).items()} == {
        "p1": ["vid0000000B"]
    }
    assert numbers.cache_path(cfg).is_file()


def test_curve_and_timeline_are_cached(setup: tuple[config.Config, Path]) -> None:
    cfg, _ = setup
    numbers.refresh(cfg)
    conn = numbers.connect(cfg)
    try:
        points = conn.execute(
            "SELECT count(*) FROM retention WHERE video_id = 'vid0000000A'"
        ).fetchone()
        none = conn.execute(
            "SELECT count(*) FROM retention WHERE video_id = 'vid0000000C'"
        ).fetchone()
        lines = conn.execute(
            "SELECT segment_id FROM timeline WHERE video_id = 'vid0000000A' ORDER BY position"
        ).fetchall()
    finally:
        conn.close()
    assert points == (5,)
    assert none == (0,)
    assert [row[0] for row in lines] == ["l0", "l1", "l2"]


def test_invalid_file_is_skipped_and_named(setup: tuple[config.Config, Path]) -> None:
    cfg, stats = setup
    bad = _doc("vid0000000D", "ep003")
    del bad["timeline"]
    bad_path = _write(stats, bad)
    broken = stats / "vid0000000E.json"
    broken.write_text("{not json", encoding="utf-8")
    report = numbers.refresh(cfg)
    assert sorted(report.read["sample-project"]) == ["vid0000000A", "vid0000000B", "vid0000000C"]
    assert [s.path for s in report.skipped] == [bad_path, broken]
    assert "timeline" in report.skipped[0].reason


def test_wrong_project_or_file_name_is_skipped(setup: tuple[config.Config, Path]) -> None:
    cfg, stats = setup
    other = _doc("vid0000000F", "ep004")
    other["project"] = "someone-else"
    _write(stats, other)
    _write(stats, _doc("vid0000000G", "ep004"), name="renamed")
    report = numbers.refresh(cfg)
    reasons = " | ".join(s.reason for s in report.skipped)
    assert "someone-else" in reasons
    assert "does not match video_id" in reasons


def test_cache_drops_a_video_the_export_dropped(setup: tuple[config.Config, Path]) -> None:
    cfg, stats = setup
    numbers.refresh(cfg)
    (stats / "vid0000000C.json").unlink()
    numbers.refresh(cfg)
    assert [v.video_id for v in numbers.videos(cfg)] == ["vid0000000A", "vid0000000B"]


def test_named_project_without_export_fails_clearly(setup: tuple[config.Config, Path]) -> None:
    cfg, _ = setup
    with pytest.raises(config.ConfigError, match="no stats path"):
        numbers.refresh(cfg, ["later"])
    with pytest.raises(config.ConfigError, match="unknown project"):
        numbers.refresh(cfg, ["nope"])


def test_missing_data_clone_fails_clearly(tmp_path: Path) -> None:
    text = CONFIG.format(data=tmp_path / "absent", stats=tmp_path)
    cfg = config.parse(text, repo_root=tmp_path / "repo")
    with pytest.raises(config.ConfigError, match="data clone"):
        numbers.refresh(cfg)


def test_cli_numbers(
    setup: tuple[config.Config, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, stats = setup
    monkeypatch.setenv(config.CONFIG_ENV, str(tmp_path / "projects.toml"))
    assert main(["numbers"]) == 0
    out = capsys.readouterr().out
    assert "sample-project ep001" in out
    assert "vid0000000B 2026-12-02 views 1840 avg 87.5% curve [p1]" in out
    assert "vid0000000C 2026-12-02 views 1840 avg - not enough data [no plan]" in out
    assert "later: no stats export yet" in out
    assert "read 3 video(s)" in out

    (stats / "vid0000000Z.json").write_text("[]", encoding="utf-8")
    assert main(["numbers", "--project", "sample-project"]) == 1
    captured = capsys.readouterr()
    assert "later" not in captured.out
    assert "skipped" in captured.err and "vid0000000Z.json" in captured.err

    assert main(["numbers", "--project", "later"]) == 2
    assert "no stats path" in capsys.readouterr().err


SAMPLE_V1_1 = Path(__file__).parent / "samples" / "stats.v1.1.json"


def test_v1_1_numbers_are_cached_next_to_v1(setup: tuple[config.Config, Path]) -> None:
    cfg, stats = setup
    doc = json.loads(SAMPLE_V1_1.read_text(encoding="utf-8"))
    doc.update(project="sample-project", video_id="vid0000000D", episode_id="ep003")
    _write(stats, doc)
    report = numbers.refresh(cfg)
    assert len(report.read["sample-project"]) == 4
    assert not report.skipped
    conn = numbers.connect(cfg)
    try:
        rows = conn.execute(
            "SELECT video_id, contract, likes, comments, shares, subscribers_gained,"
            " title_version, cover_version FROM videos WHERE video_id IN"
            " ('vid0000000A', 'vid0000000D') ORDER BY video_id"
        ).fetchall()
        traffic = dict(
            conn.execute(
                "SELECT source, views FROM traffic WHERE video_id = 'vid0000000D'"
            ).fetchall()
        )
    finally:
        conn.close()
    assert rows == [
        ("vid0000000A", "stats/v1", None, None, None, None, None, None),
        ("vid0000000D", "stats/v1.1", 96, 7, 12, 4, "t2", None),
    ]
    assert traffic == {"SHORTS": 1702, "YT_CHANNEL": 81, "YT_SEARCH": 40, "EXT_URL": 17}


def test_public_counters_are_cached_with_their_source(
    setup: tuple[config.Config, Path],
) -> None:
    cfg, stats = setup
    doc = json.loads((SAMPLE_V1_1.parent / "stats.v1.2.json").read_text(encoding="utf-8"))
    doc.update(project="sample-project", video_id="vid0000000E", episode_id="ep004")
    doc["totals"] = {
        "views": 6358,
        "engaged_views": None,
        "average_view_percentage": None,
        "average_view_duration_s": None,
        "source": "public",
    }
    doc["retention"] = {"status": "not_enough_data"}
    del doc["traffic"]
    _write(stats, doc)
    report = numbers.refresh(cfg)
    assert not report.skipped
    found = {v.video_id: v for v in numbers.videos(cfg, "sample-project")}
    assert found["vid0000000E"].views == 6358
    assert found["vid0000000E"].totals_source == "public"
    assert found["vid0000000A"].totals_source == "analytics"


def test_an_older_cache_is_rebuilt(setup: tuple[config.Config, Path]) -> None:
    cfg, _ = setup
    path = numbers.cache_path(cfg)
    path.parent.mkdir(exist_ok=True)
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE videos (project TEXT, video_id TEXT PRIMARY KEY)")
    old.execute("INSERT INTO videos VALUES ('sample-project', 'stale000000')")
    old.commit()
    old.close()
    numbers.refresh(cfg)
    ids = [v.video_id for v in numbers.videos(cfg, "sample-project")]
    assert ids == ["vid0000000A", "vid0000000B", "vid0000000C"]
