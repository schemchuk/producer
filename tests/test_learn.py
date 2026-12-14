"""T16: the self-learning loop (spec F12, ADR 010, criterion 9)."""

import json
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from producer import config, learn, learning, scan

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
LIMIT_TEST = """\
import yaml

def test_limit():
    doc = yaml.safe_load(open("knowledge/market/fast-from-zero.yaml"))
    assert doc["any_of"]["subscribers"] >= 1000
"""
RULE = "any_of:\n  subscribers: 10000\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A small repo like the live clone: knowledge files, learn.yaml and one real test."""
    root = tmp_path / "repo"
    (root / "knowledge" / "market").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "knowledge" / "market" / "fast-from-zero.yaml").write_text(RULE)
    (root / "knowledge" / "sources.yaml").write_text("sources: []\n")
    (root / "knowledge" / "learn.yaml").write_text(
        (config.REPO_ROOT / "knowledge" / "learn.yaml").read_text()
    )
    (root / "tests" / "test_limit.py").write_text(LIMIT_TEST)
    _git(tmp_path, "init", "-q", "-b", "main", str(root))
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "init")
    return root


@pytest.fixture
def cfg(tmp_path: Path) -> config.Config:
    (tmp_path / "data").mkdir()
    return config.Config(data=tmp_path / "data", projects=())


def _lesson(value: str) -> learn.Lesson:
    return learn.Lesson(
        file="market/fast-from-zero.yaml",
        old="subscribers: 10000\n",
        new=f"subscribers: {value}\n",
        title=f"subscribers threshold {value}",
        why="test",
        source="market",
    )


def test_a_lesson_that_breaks_a_test_is_dropped_and_logged(repo: Path, cfg: config.Config) -> None:
    summary = learn.run(cfg, repo, now=NOW, lessons=[_lesson("10")], push=False)
    assert summary.kept == [] and summary.dropped[0]["status"] == "dropped"
    assert (repo / "knowledge/market/fast-from-zero.yaml").read_text() == RULE
    assert _git(repo, "status", "--porcelain") == ""
    assert len(_git(repo, "log", "--oneline").splitlines()) == 1
    log = learn.read_log(cfg)
    assert log[0]["id"] == "lesson-0001" and log[0]["reason"] == "tests failed"
    assert "test_limit" in log[0]["tests"]


def test_a_kept_lesson_is_one_commit_and_rolls_back(repo: Path, cfg: config.Config) -> None:
    summary = learn.run(cfg, repo, now=NOW, lessons=[_lesson("5000")], push=False)
    entry = summary.kept[0]
    assert "subscribers: 5000" in (repo / "knowledge/market/fast-from-zero.yaml").read_text()
    assert f"Lesson: {entry['id']}" in _git(repo, "log", "-1", "--format=%B")
    learn.undo(cfg, entry["id"], repo, push=False)
    assert (repo / "knowledge/market/fast-from-zero.yaml").read_text() == RULE
    assert learn.read_log(cfg)[0]["status"] == "undone"
    # an undone lesson is never offered again
    again = learn.run(cfg, repo, now=NOW, lessons=[_lesson("5000")], push=False)
    assert again.kept == [] and again.dropped == []


def test_lessons_one_by_one(repo: Path, cfg: config.Config) -> None:
    second = learn.Lesson(
        "market/fast-from-zero.yaml", "any_of:\n", "# kept\nany_of:\n", "note", "t", "market"
    )
    summary = learn.run(cfg, repo, now=NOW, lessons=[_lesson("10"), second], push=False)
    assert [e["id"] for e in summary.dropped] == ["lesson-0001"]
    assert [e["id"] for e in summary.kept] == ["lesson-0002"]


def test_a_lesson_outside_the_allowed_files_is_refused(repo: Path, cfg: config.Config) -> None:
    bad = [
        learn.Lesson("sources.yaml", "sources: []\n", "sources: [x]\n", "x", "t", "market"),
        learn.Lesson("../tests/test_limit.py", "import", "#", "x", "t", "market"),
        learn.Lesson("market/fast-from-zero.yaml", "nothing", "x", "x", "t", "market"),
    ]
    summary = learn.run(cfg, repo, now=NOW, lessons=bad, push=False, check=_never)
    assert [e["status"] for e in summary.dropped] == ["refused"] * 3
    assert _git(repo, "status", "--porcelain") == ""


def _never(repo: Path) -> tuple[bool, str]:
    raise AssertionError("tests must not run for a refused lesson")


def test_undo_refuses_unknown_and_tests_failing_without_it(repo: Path, cfg: config.Config) -> None:
    with pytest.raises(learn.LearnError, match="no kept lesson"):
        learn.undo(cfg, "lesson-0099", repo, push=False)
    entry = learn.run(cfg, repo, now=NOW, lessons=[_lesson("5000")], push=False).kept[0]
    with pytest.raises(learn.LearnError, match="tests fail without it"):
        learn.undo(cfg, entry["id"], repo, push=False, check=lambda r: (False, "boom"))
    assert "subscribers: 5000" in (repo / "knowledge/market/fast-from-zero.yaml").read_text()
    assert _git(repo, "status", "--porcelain") == ""


def test_run_refuses_a_dirty_clone(repo: Path, cfg: config.Config) -> None:
    (repo / "knowledge/market/fast-from-zero.yaml").write_text("changed\n")
    summary = learn.run(cfg, repo, now=NOW, lessons=[_lesson("5000")])
    assert summary.problem and "незбережені" in summary.problem
    assert learn.read_log(cfg) == []


def test_market_lessons_drop_only_barren_queries(cfg: config.Config) -> None:
    queries = scan.load_queries(config.REPO_ROOT / "knowledge/market/queries.yaml")
    barren, good = queries[0].q, queries[1].q
    for day in range(4):
        scan.log_yields(
            cfg,
            date(2026, 12, 1 + day),
            [
                {"q": barren, "channels": 30, "kept": 0, "new": 0},
                {"q": good, "channels": 30, "kept": 2, "new": 1},
            ],
        )
    settings = learn.load_settings()
    lessons, note = learn.market_lessons(cfg, settings, config.REPO_ROOT)
    assert note is None
    assert [lesson.old.strip() for lesson in lessons] == [f'- {{q: "{barren}", language: en}}']
    assert lessons[0].new == "" and learn.allowed(lessons[0].file, settings)
    # never below min_queries
    settings["queries"]["min_queries"] = len(queries)
    assert learn.market_lessons(cfg, settings, config.REPO_ROOT)[0] == []


def test_market_lessons_wait_for_enough_runs(cfg: config.Config) -> None:
    scan.log_yields(cfg, date(2026, 12, 3), [{"q": "x", "channels": 1, "kept": 0, "new": 0}])
    lessons, note = learn.market_lessons(cfg, learn.load_settings(), config.REPO_ROOT)
    assert lessons == [] and note and "1 раз(и) з 4" in note


def test_lessons_may_not_touch_his_files() -> None:
    settings = learn.load_settings()
    for file in ("sources.yaml", "gate.yaml", "learning.yaml", "learn.yaml", "grow/actions.yaml"):
        assert not learn.allowed(file, settings), file
    assert learn.allowed("quality/early-drop.yaml", settings)


def test_message_in_and_after_the_learning_month(cfg: config.Config) -> None:
    summary = learn.Summary(kept=[{"id": "lesson-0001", "title": "drop query 'x'"}])
    month = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
    text, kind = learn.message(summary, month, NOW)
    assert kind == "working" and "збережено 1" in text and "undo-lesson" not in text
    text, kind = learn.message(summary, month, datetime(2027, 1, 5, tzinfo=UTC))
    assert kind == "report" and "producer undo-lesson lesson-0001" in text
    text, kind = learn.message(learn.Summary(problem="git pull: x"), month, NOW)
    assert kind == "request"


def test_waiting_names_every_empty_source(cfg: config.Config) -> None:
    notes = learn.waiting(cfg)
    assert len(notes) == 4
    (cfg.data / "records").mkdir()
    (cfg.data / "records" / "actions.json").write_text(json.dumps({"actions": [{"id": 1}]}))
    assert len(learn.waiting(cfg)) == 3


def test_a_zero_says_what_each_source_lacks() -> None:
    month = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
    waiting = ["Hivewood: loop у вікні (0 з 10 відео)", "ринок: 2 раз(и) з 4"]
    for when in (NOW, datetime(2027, 1, 5, tzinfo=UTC)):
        text, _ = learn.message(learn.Summary(waiting=waiting), month, when)
        assert "бракує" in text
        assert "• Hivewood: loop у вікні (0 з 10 відео)" in text and "• ринок: 2" in text
    text, _ = learn.message(learn.Summary(kept=[{"id": "l", "title": "t"}]), month, NOW)
    assert "бракує" not in text


def test_the_market_part_is_in_the_summary_in_and_after_the_month() -> None:
    month = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
    market = ["Ринок: що росте з нуля", "• затишні: 2 каналів"]
    for when in (NOW, datetime(2027, 1, 5, tzinfo=UTC)):
        text, _ = learn.message(learn.Summary(market=market), month, when)
        assert "• затишні: 2 каналів" in text


def test_he_hears_of_a_daily_run_only_on_mondays_or_when_something_changed() -> None:
    tuesday, monday = datetime(2026, 12, 15, tzinfo=UTC), datetime(2026, 12, 14, tzinfo=UTC)
    quiet = learn.Summary(waiting=["x"])
    assert not learn.worth_sending(quiet, False, tuesday)
    assert learn.worth_sending(quiet, False, monday)
    assert learn.worth_sending(quiet, True, tuesday)
    assert learn.worth_sending(learn.Summary(dropped=[{"id": "l"}]), False, tuesday)
