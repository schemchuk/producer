"""Learn from his projects' changes (T26, AC9): judged before / after their window."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

from producer import config, grow, his, his_learn, learn, levers, plan

SAMPLE = Path(__file__).parent / "samples" / "stats.v1.1.json"
APPLIED = datetime(2027, 3, 1, 10, 0, tzinfo=UTC)
PLAN_ID = "2027-03-01-hivewood"
SETTINGS = his_learn.Settings(min_videos=3, margin=0.05)
KNOWLEDGE = config.REPO_ROOT / "knowledge"


def _doc(index: int, published: datetime, avp: float) -> dict[str, Any]:
    doc: dict[str, Any] = copy.deepcopy(json.loads(SAMPLE.read_text(encoding="utf-8")))
    doc.update(project="hivewood", video_id=f"vid{index:08d}", episode_id=f"ep{index:03d}")
    doc["published_at"] = published.strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["totals"]["average_view_percentage"] = avp
    return doc


def _setup(tmp_path: Path, after: list[float], gap: timedelta = timedelta(days=1)) -> config.Config:
    """Ten videos before the change at 50%, then one video per `gap` at the given percents."""
    data, stats = tmp_path / "data", tmp_path / "stats"
    data.mkdir()
    stats.mkdir()
    videos = [(APPLIED - timedelta(days=10 - i), 50.0) for i in range(10)]
    videos += [(APPLIED + gap * (i + 1), avp) for i, avp in enumerate(after)]
    for i, (when, avp) in enumerate(videos):
        (stats / f"vid{i:08d}.json").write_text(json.dumps(_doc(i, when, avp)), "utf-8")
    text = f'[data]\npath = "{data}"\n[[project]]\nname = "hivewood"\nkind = "his"\n'
    text += f'stats = "{stats}"\n'
    return config.parse(text, repo_root=tmp_path / "repo")


def _change(
    cfg: config.Config,
    lever: str = "length",
    field: str | None = None,
    new: str = '{"min": 10, "max": 25}',
    rule: str = "low-watch",
) -> grow.Action:
    item = {"id": PLAN_ID, "project": "hivewood", "status": "change", "videos": 10,
            "numbers": {"avp_median": 50.0}, "lever": lever, "rule": rule,
            "change": {"to": json.loads(new)}, "reason": "r"}  # fmt: skip
    folder = cfg.data / plan.FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "2027-03-01.json").write_text(json.dumps({"items": [item]}), "utf-8")
    action = grow.Action(
        id=f"his-{len(grow.Log(cfg.data).all()) + 1:04d}", channel="hivewood",
        field=field or lever, old='{"min": 10, "max": 30}', new=new, why="r", cost_eur=0.0,
        legal_doubt=False, status=grow.DONE, at="2027-03-01T10:00:00Z", plan=PLAN_ID,
        pr="https://github.com/schemchuk/hivewood/pull/1",
    )  # fmt: skip
    with grow.Log(cfg.data).edit() as log:
        log.append(action)
    return action


class Undo:
    def __init__(self, cfg: config.Config, fail: str | None = None) -> None:
        self.cfg, self.fail = cfg, fail
        self.calls: list[str] = []

    def __call__(self, action_id: str) -> grow.Action:
        self.calls.append(action_id)
        if self.fail:
            raise his.ApplyError(self.fail)
        with grow.Log(self.cfg.data).edit() as log:
            for a in log:
                if a.id == action_id:
                    a.status, a.revert_pr = grow.UNDONE, "https://github.com/x/y/pull/2"
                    return a
        raise AssertionError(action_id)


def _run(cfg: config.Config, now: datetime, undo: his_learn.Undo | None) -> his_learn.Result:
    return his_learn.run(
        cfg, levers.load(), plan.load_rules(), SETTINGS, KNOWLEDGE, undo, now
    )  # fmt: skip


def test_a_change_that_helped_stays_and_becomes_a_lever_map_lesson(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [70.0] * 10)
    _change(cfg)
    undo = Undo(cfg)
    result = _run(cfg, APPLIED + timedelta(days=11), undo)
    [j] = result.judged
    assert (j.verdict, j.metric, j.before, j.after, j.videos) == ("helped", "avp_median",
                                                                  50.0, 70.0, 10)  # fmt: skip
    assert undo.calls == []
    [lesson] = result.lessons
    assert lesson.file == "his/levers.yaml" and lesson.source == "his"
    text = (KNOWLEDGE / lesson.file).read_text(encoding="utf-8")
    assert text.count(lesson.old) == 1
    changed = levers.parse(yaml.safe_load(text.replace(lesson.old, lesson.new)))
    assert changed.project("hivewood").lever("length").now == {"min": 10, "max": 25}
    before = levers.load()
    for name in ("hivewood", "beekeeper"):  # nothing else of the map moved
        for old, new in zip(before.project(name).levers, changed.project(name).levers,
                            strict=True):  # fmt: skip
            if (name, old.id) != ("hivewood", "length"):
                assert old == new
    assert "his-0001" in lesson.why and "50.0 -> 70.0" in lesson.why
    assert "допомогла" in his_learn.lines(result)[0]
    # judged once: the next week finds nothing
    assert _run(cfg, APPLIED + timedelta(days=18), undo).judged == []


def test_a_change_that_hurt_is_undone_and_logged(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [40.0] * 10)
    _change(cfg)
    undo = Undo(cfg)
    result = _run(cfg, APPLIED + timedelta(days=11), undo)
    assert undo.calls == ["his-0001"] and result.lessons == []
    [logged] = his_learn.read_judged(cfg)
    assert logged["verdict"] == "hurt" and logged["undo_pr"].endswith("/pull/2")
    assert "зашкодила" in his_learn.lines(result)[0] and "відкотив" in his_learn.lines(result)[0]


def test_a_window_not_yet_over_is_not_judged(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [40.0] * 4)
    _change(cfg)
    undo = Undo(cfg)
    result = _run(cfg, APPLIED + timedelta(days=5), undo)
    assert result.judged == [] and undo.calls == [] and his_learn.read_judged(cfg) == []
    assert result.notes == ["Hivewood: length у вікні (4 з 10 відео)"]


def test_the_window_ends_after_its_days_and_counts_only_its_videos(tmp_path: Path) -> None:
    # one video every 3 days: 4 inside 14 days, the fifth (day 15) is after the window
    cfg = _setup(tmp_path, [52.0, 52.0, 51.0, 49.0, 10.0], gap=timedelta(days=3))
    _change(cfg)
    [j] = _run(cfg, APPLIED + timedelta(days=16), Undo(cfg)).judged
    assert j.videos == 4 and j.verdict == "flat"


def test_too_few_videos_in_the_window_is_unclear_and_stays(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [10.0, 10.0], gap=timedelta(days=3))
    _change(cfg)
    undo = Undo(cfg)
    [j] = _run(cfg, APPLIED + timedelta(days=15), undo).judged
    assert j.verdict == "unclear" and undo.calls == []


def test_a_failed_undo_is_not_kept_and_is_tried_again(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [40.0] * 10)
    _change(cfg)
    result = _run(cfg, APPLIED + timedelta(days=11), Undo(cfg, fail="changed later"))
    assert result.judged[0].problem == "changed later" and his_learn.read_judged(cfg) == []
    assert "спробую знову" in his_learn.lines(result)[0]
    again = Undo(cfg)
    _run(cfg, APPLIED + timedelta(days=18), again)
    assert again.calls == ["his-0001"]


def test_a_dry_run_judges_and_writes_nothing(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [40.0] * 10)
    _change(cfg)
    result = _run(cfg, APPLIED + timedelta(days=11), None)
    assert result.judged[0].verdict == "hurt" and result.judged[0].undo_pr is None
    assert his_learn.read_judged(cfg) == []
    assert grow.Log(cfg.data).all()[0].status == grow.DONE


def test_an_ordered_edit_and_a_words_lever_teach_no_map_lesson(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [70.0] * 10)
    _change(cfg, field="edit", new='"edit/005-1"')
    _change(cfg, lever="loop", new='"brief"', rule="no-loop")
    result = _run(cfg, APPLIED + timedelta(days=11), Undo(cfg))
    assert [j.action for j in result.judged] == ["his-0002"]  # the edit is not a lever
    assert result.judged[0].verdict == "helped" and result.lessons == []


def test_the_verdicts_and_a_lever_without_now_gets_one(tmp_path: Path) -> None:
    assert his_learn.verdict(50.0, 52.0, 0.05) == "flat"
    assert his_learn.verdict(50.0, 53.0, 0.05) == "helped"
    assert his_learn.verdict(50.0, 47.0, 0.05) == "hurt"
    assert his_learn.verdict(None, 47.0, 0.05) == "unclear"
    j = his_learn.Judged("his-0001", "hivewood", "release-time", PLAN_ID, "r", "avp_median",
                         50.0, 60.0, 10, "helped", "2027-03-15", new='"19:00"')  # fmt: skip
    lesson = his_learn.lesson(j, levers.load(), KNOWLEDGE)
    assert lesson is not None and lesson.new.count('now: "19:00"') == 1
    assert lesson.new.count("now:") == 1
    # a map whose lever has no `now` line: one is added before `words`
    knowledge = tmp_path / "knowledge"
    (knowledge / "his").mkdir(parents=True)
    text = (KNOWLEDGE / "his" / "levers.yaml").read_text(encoding="utf-8")
    text = text.replace('        now: "18:00"\n', "", 1)
    (knowledge / "his" / "levers.yaml").write_text(text, encoding="utf-8")
    added = his_learn.lesson(j, levers.load(knowledge / "his" / "levers.yaml"), knowledge)
    assert added is not None and text.count(added.old) == 1
    assert added.new.endswith('        now: "19:00"\n        words: false\n')
    loaded = levers.parse(yaml.safe_load(text.replace(added.old, added.new)))
    assert loaded.project("hivewood").lever("release-time").now == "19:00"


def test_the_lesson_runs_through_learn_and_is_kept_when_tests_pass(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    shutil.copytree(KNOWLEDGE, root / "knowledge")

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "init")
    git("config", "user.name", "t")
    git("config", "user.email", "t@t")
    cfg = _setup(tmp_path, [70.0] * 10)
    _change(cfg)
    result = _run(cfg, APPLIED + timedelta(days=11), Undo(cfg))
    summary = learn.run(cfg, root, check=lambda r: (True, ""), now=APPLIED, lessons=[],
                        push=False, more=result.lessons)  # fmt: skip
    [kept] = summary.kept
    assert kept["source"] == "his"
    loaded = levers.load(root / "knowledge" / "his" / "levers.yaml")
    assert loaded.project("hivewood").lever("length").now == {"min": 10, "max": 25}


def test_learn_settings_for_his_projects_load() -> None:
    s = his_learn.settings(learn.load_settings())
    assert s.min_videos >= 1 and 0 < s.margin < 1
    assert learn.allowed("his/levers.yaml", learn.load_settings())
    assert not learn.allowed("his/plan.yaml", learn.load_settings())
    with pytest.raises(ValueError):
        his_learn.settings({"his": {"min_videos": 0}})


def test_no_change_yet_is_said_as_waiting(tmp_path: Path) -> None:
    cfg = _setup(tmp_path, [])
    result = _run(cfg, APPLIED, Undo(cfg))
    assert result.judged == [] and result.notes == [
        "його проєкти: ще жодної застосованої зміни важеля"
    ]


def test_the_summary_lists_judged_changes_after_the_month() -> None:
    from datetime import date

    from producer import learning

    summary = learn.Summary(his=["Hivewood: зміна his-0001 (length) допомогла"])
    month = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
    text, kind = learn.message(summary, month, APPLIED)
    assert kind == "report" and "• Hivewood: зміна his-0001" in text
    assert "оцінено: 1" in text
