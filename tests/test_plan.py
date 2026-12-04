"""The weekly growth plan of his projects (T21): rules pick one lever, the model the reason."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from brain.claude import Job

from producer import cli, config, levers, plan, weekly

SAMPLE = Path(__file__).parent / "samples" / "stats.v1.1.json"
NOW = datetime(2026, 12, 14, 9, 30, tzinfo=UTC)
REASON = "Медіана перегляду 50%: глядач іде до кінця рідко, коротше відео це покаже."


class Asker:
    """Answers the plan's job with a fixed reason; counts the tasks."""

    def __init__(self, reason: str = REASON) -> None:
        self.reason = reason
        self.tasks: list[str] = []
        self.jobs: list[str] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        self.jobs.append(job.name)
        self.tasks.append(task)
        return {"reason": self.reason}


def _doc(project: str, index: int, published: datetime, **totals: Any) -> dict[str, Any]:
    doc: dict[str, Any] = copy.deepcopy(json.loads(SAMPLE.read_text(encoding="utf-8")))
    doc["project"] = project
    doc["video_id"] = f"vid{index:08d}"
    doc["episode_id"] = f"ep{index:03d}"
    doc["published_at"] = published.strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["totals"].update(totals)
    return doc


def _setup(
    tmp_path: Path,
    project: str = "hivewood",
    videos: int = 6,
    start: datetime = NOW - timedelta(days=20),
    **totals: Any,
) -> config.Config:
    data, stats = tmp_path / "data", tmp_path / "stats"
    data.mkdir()
    stats.mkdir()
    for i in range(videos):
        doc = _doc(project, i, start + timedelta(days=i), **totals)
        (stats / f"{doc['video_id']}.json").write_text(json.dumps(doc), encoding="utf-8")
    text = f'[data]\npath = "{data}"\n[[project]]\nname = "{project}"\nkind = "his"\n'
    text += f'stats = "{stats}"\n'
    return config.parse(text, repo_root=tmp_path / "repo")


def _add(cfg: config.Config, project: str, first: int, count: int, start: datetime) -> None:
    stats = cfg.project(project).stats_dir()
    for i in range(first, first + count):
        doc = _doc(project, i, start + timedelta(hours=i))
        (stats / f"{doc['video_id']}.json").write_text(json.dumps(doc), encoding="utf-8")


def _earlier(cfg: config.Config, date: str, project: str, lever: str) -> None:
    folder = cfg.data / plan.FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    item = {"project": project, "status": "change", "lever": lever}
    (folder / f"{date}.json").write_text(json.dumps({"date": date, "items": [item]}), "utf-8")


def test_repo_rules_load_and_every_rule_names_a_lever_on_the_map() -> None:
    rules = plan.load_rules()
    lever_map = levers.load()
    ids = {lever.id for p in lever_map.projects.values() for lever in p.levers}
    assert rules.rules
    assert all(rule.lever in ids for rule in rules.rules)


def test_under_the_minimum_it_says_not_enough_data_and_asks_no_model(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, videos=3, average_view_percentage=40.0)
    asker = Asker()
    result = plan.run(cfg, levers.load(), asker, NOW)
    item = result.items[0]
    assert item.status == "not-enough-data" and item.lever is None
    assert asker.tasks == []
    assert "Hivewood: замало даних (3 відео, треба 5)." in plan.lines(result, levers.load())


def test_low_watch_shortens_the_length_by_its_step(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    asker = Asker()
    result = plan.run(cfg, levers.load(), asker, NOW)
    item = result.items[0]
    assert (item.status, item.lever, item.rule) == ("change", "length", "low-watch")
    assert item.change == {"to": {"min": 10, "max": 25}}
    assert item.reason == REASON
    assert asker.jobs == ["his-plan"]
    assert '"avp_median": 50.0' in asker.tasks[0]
    line = plan.lines(result, levers.load())[1]
    assert line.startswith("Hivewood: важіль length (10–30 → 10–25).")
    path = plan.write(cfg, result)
    assert path == cfg.data / "records" / "his" / "2026-12-14.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["items"][0]["id"] == "2026-12-14-hivewood"
    assert saved["items"][0]["numbers"]["avp_median"] == 50.0


def test_a_words_lever_gets_a_brief_never_text(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=80.0)
    result = plan.run(cfg, levers.load(), Asker(), NOW)
    item = result.items[0]
    assert (item.lever, item.change) == ("loop", {"brief": "loop-back"})
    line = plan.lines(result, levers.load())[1]
    assert "бриф письменнику проєкту: Кінець веде назад у початок" in line


def test_the_factory_ending_moves_by_a_number(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, project="beekeeper", likes=10)  # 10 per 1840 views: under 3 per 100
    result = plan.run(cfg, levers.load(), Asker(), NOW)
    item = result.items[0]
    assert (item.lever, item.rule, item.change) == ("ending", "few-likes-card", {"to": 4})


def test_numbers_in_range_keep_everything(tmp_path: Path) -> None:
    cfg = _setup(tmp_path)  # the sample: 87.5% watched, 5 likes per 100, 92% from the feed
    asker = Asker()
    result = plan.run(cfg, levers.load(), asker, NOW)
    assert result.items[0].status == "keep"
    assert asker.tasks == []


def test_a_lever_inside_its_window_is_not_picked_again(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    _earlier(cfg, "2026-12-07", "hivewood", "length")
    asker = Asker()
    item = plan.run(cfg, levers.load(), asker, NOW).items[0]
    assert (item.status, item.lever, item.until) == ("hold", "length", "2026-12-20")
    assert asker.tasks == []


def test_the_window_ends_after_its_days(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    _earlier(cfg, "2026-11-30", "hivewood", "length")
    assert plan.run(cfg, levers.load(), Asker(), NOW).items[0].status == "change"


def test_the_window_ends_after_its_videos(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    _earlier(cfg, "2026-12-10", "hivewood", "length")
    _add(cfg, "hivewood", 100, 10, datetime(2026, 12, 11, tzinfo=UTC))
    held = plan.run(cfg, levers.load(), Asker(), NOW).items[0]
    assert held.status != "hold"


@pytest.mark.parametrize(
    ("lever_id", "change"),
    [
        ("hook", {"to": "Кума вже біжить"}),  # words written as a value
        ("hook", {"brief": "Перший рядок: «Кума вже біжить»"}),  # a brief that is text
        ("hook", {"brief": "hook-sooner", "to": "x"}),
        ("length", {"to": {"min": 10, "max": 90}}),  # over the range
        ("length", {"to": {"min": 10, "max": 30}}),  # the value it has now
        ("length", {"brief": "hook-sooner"}),  # a brief on a lever without words
        ("release-time", {"to": "23:30"}),
    ],
)
def test_a_change_out_of_range_or_written_as_text_is_refused(
    lever_id: str, change: dict[str, Any]
) -> None:
    lever = levers.load().project("hivewood").lever(lever_id)
    with pytest.raises(plan.PlanError):
        plan.check(lever, change, plan.load_rules())


def test_a_step_out_of_range_is_skipped_not_written(tmp_path: Path) -> None:
    rules = plan.load_rules()
    wide = plan.Rule("too-far", "avp_median", 60, "length", step={"min": 0, "max": -100})
    rules = plan.Rules(**{**rules.__dict__, "rules": (wide,)})
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    item = plan.run(cfg, levers.load(), Asker(), NOW, rules=rules).items[0]
    assert (item.status, item.skipped) == ("keep", ["too-far"])


def test_a_reason_too_long_is_refused(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    with pytest.raises(plan.PlanError, match="reason"):
        plan.run(cfg, levers.load(), Asker("слово " * 100), NOW)


def test_the_project_note_goes_to_the_model(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "2026-12-13.md").write_text("Тиждень: довгі серії дивляться гірше.", "utf-8")
    project = config.Project("hivewood", "his", cfg.projects[0].stats, notes)
    cfg = config.Config(cfg.data, (project,))
    asker = Asker()
    plan.run(cfg, levers.load(), asker, NOW)
    assert "довгі серії дивляться гірше" in asker.tasks[0]


@pytest.mark.parametrize(
    "raw",
    [
        {"id": "r", "when": {"metric": "views", "below": 1}, "lever": "hook", "brief": "b"},
        {"id": "r", "when": {"metric": "avp_median", "below": 1}, "lever": "hook"},
        {"id": "r", "when": {"metric": "avp_median", "below": 1}, "lever": "x", "brief": "nope"},
        {"id": "r", "when": {"metric": "avp_median", "below": 1}, "lever": "x", "step": "a"},
    ],
)
def test_bad_rules_fail_clearly(raw: dict[str, Any]) -> None:
    with pytest.raises(plan.PlanError):
        plan._rule(raw, {"b": "text"})


def test_the_weekly_report_ends_with_the_plan(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    lines = weekly.growth(cfg, Asker(), NOW)
    assert lines[0] == "Ріст його проєктів:"
    assert lines[1].startswith("Hivewood: важіль length")
    assert (cfg.data / "records" / "his" / "2026-12-14.json").is_file()


def test_the_weekly_report_names_a_failed_plan(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    lines = weekly.growth(cfg, Asker("слово " * 100), NOW)
    assert lines[0].startswith("План росту не склався:")


def test_projects_off_the_map_get_no_section(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, project="sample-project", average_view_percentage=50.0)
    assert weekly.growth(cfg, Asker(), NOW) == []


def test_cli_dry_run_prints_and_keeps_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _setup(tmp_path, average_view_percentage=50.0)
    monkeypatch.setattr(config, "load", lambda path=None: cfg)
    assert cli._his_plan([], dry_run=True, asker=Asker(), now=NOW) == 0
    assert "Hivewood: важіль length" in capsys.readouterr().out
    assert not (cfg.data / "records").exists()
