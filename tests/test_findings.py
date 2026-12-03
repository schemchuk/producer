import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from brain.claude import Claude, ClaudeError, Job
from brain.claude import Run as ClaudeRun

import curves
from curves import FIVE_SHAPES, stats_doc
from producer import config, contracts, findings, numbers
from producer.cli import main

ANSWER = Path(__file__).parent / "samples" / "hypothesis.answer.json"
NOW = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)
CONFIG = """
[data]
path = "{data}"

[[project]]
name = "sample-project"
kind = "his"
stats = "{stats}"
"""
FIVE = FIVE_SHAPES


class Recorded:
    """Gives back the answer `claude -p` gave on these five curves (2026-12-03)."""

    def __init__(self, answer: dict[str, Any] | None = None) -> None:
        self.answer = answer or json.loads(ANSWER.read_text(encoding="utf-8"))
        self.tasks: list[str] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        self.tasks.append(task)
        return self.answer


def _setup(tmp_path: Path, videos: list[tuple[str, Any]] = FIVE) -> tuple[config.Config, Path]:
    data, stats = tmp_path / "data", tmp_path / "stats"
    data.mkdir()
    stats.mkdir()
    for video_id, shape in videos:
        doc = stats_doc(shape, video_id)
        (stats / f"{video_id}.json").write_text(json.dumps(doc), encoding="utf-8")
    text = CONFIG.format(data=data, stats=stats)
    (tmp_path / "projects.toml").write_text(text, encoding="utf-8")
    cfg = config.parse(text, repo_root=tmp_path / "repo")
    numbers.refresh(cfg)
    return cfg, tmp_path / "projects.toml"


def test_a_run_writes_the_days_file_that_meets_findings_v1(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path)
    run = findings.run(cfg, Recorded(), now=NOW)
    assert run.path == cfg.data / "findings" / "2026-12-10.json"
    doc = contracts.load(run.path, "findings")
    assert doc["made_at"] == "2026-12-10T06:00:00Z"
    got = {
        (f["rule"], f["source"]["video_id"], tuple(f["target"].items())) for f in doc["findings"]
    }
    assert got == {
        ("rewatch", "vid0000000C", (("line_id", "l2"),)),
        ("early-drop", "vid0000000D", (("line_id", "l0"),)),
        ("weak-finish", "vid0000000D", (("line_id", "l3"),)),
        ("boundary-drop", "vid0000000E", (("line_id", "l2"),)),
    }
    assert run.not_enough == {}


def test_every_finding_names_video_moment_and_target_and_no_line_text(tmp_path: Path) -> None:
    """AC13: the video, the moment and the beat, shot or line by id; no text of a line."""
    cfg, _ = _setup(tmp_path)
    asker = Recorded()
    run = findings.run(cfg, asker, now=NOW)
    timeline_ids = {f"l{i}" for i in range(4)}
    for item in run.findings:
        assert item["source"]["video_id"]
        assert item["moment"]["end_s"] > item["moment"]["start_s"]
        assert set(item["target"].values()) <= timeline_ids
    # The model is given ids and numbers only: no key could carry a line's text.
    [task] = asker.tasks
    hits = json.loads(task.split("```json\n", 1)[1].split("\n```", 1)[0])
    allowed = {
        "id",
        "rule",
        "rule_says",
        "project",
        "video_length_s",
        "moment_s",
        "target",
        "metric",
        "value",
        "baseline",
        "baseline_kind",
        "videos",
        "confidence",
    }
    assert all(set(hit) == allowed for hit in hits)


def test_below_five_videos_the_file_is_empty_and_says_not_enough(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, FIVE[:4])
    asker = Recorded()
    run = findings.run(cfg, asker, now=NOW)
    assert asker.tasks == []  # no hit, no model call
    assert run.findings == []
    assert run.not_enough == {"sample-project": 4}
    assert contracts.load(cfg.data / "findings" / "2026-12-10.json", "findings")["findings"] == []


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda a: a["hypotheses"].pop(), "no answer for"),
        (lambda a: a["hypotheses"].append(dict(a["hypotheses"][0])), "answered twice"),
        (lambda a: a["hypotheses"][0].update(id="made-up"), "unknown hit id"),
    ],
)
def test_a_broken_answer_writes_nothing(tmp_path: Path, change: Any, error: str) -> None:
    cfg, _ = _setup(tmp_path)
    answer = json.loads(ANSWER.read_text(encoding="utf-8"))
    change(answer)
    with pytest.raises(ClaudeError, match=error):
        findings.run(cfg, Recorded(answer), now=NOW)
    assert not (cfg.data / "findings").exists()


def test_the_brains_runner_reads_the_producers_prompt(tmp_path: Path) -> None:
    """The real `brain.claude` path, with `claude` replaced by the recorded answer."""
    cfg, _ = _setup(tmp_path)
    seen: list[str] = []

    def runner(args: Sequence[str], stdin: str, cwd: Path, timeout: int) -> ClaudeRun:
        seen.append(stdin)
        assert "--tools" in args and args[args.index("--tools") + 1] == ""
        body = {
            "subtype": "success",
            "is_error": False,
            "structured_output": json.loads(ANSWER.read_text(encoding="utf-8")),
        }
        return ClaudeRun(0, json.dumps(body))

    asker = Claude(prompts=findings.PROMPTS, runner=runner, cwd=tmp_path)
    run = findings.run(cfg, asker, now=NOW)
    assert len(run.findings) == 4
    assert seen[0].startswith("# Job: hypotheses for quality findings")
    assert "yt-retention" in seen[0]


def test_cli_prints_findings_and_not_enough(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg, path = _setup(tmp_path)
    monkeypatch.setenv(config.CONFIG_ENV, str(path))
    monkeypatch.setattr(findings, "claude", Recorded)
    assert main(["findings"]) == 0
    out = capsys.readouterr().out
    assert "vid0000000E 4.5-5.5s line l2 boundary-drop [high]" in out
    assert "4 finding(s) in" in out


def test_cli_unknown_project_is_a_config_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _, path = _setup(tmp_path)
    monkeypatch.setenv(config.CONFIG_ENV, str(path))
    monkeypatch.setattr(findings, "claude", Recorded)
    assert main(["findings", "--project", "nobody"]) == 2
    assert "unknown project" in capsys.readouterr().err


TWO = """
[data]
path = "{data}"

[[project]]
name = "hivewood"
kind = "his"
stats = "{hivewood}"

[[project]]
name = "beekeeper"
kind = "his"
stats = "{beekeeper}"
"""


def _two(
    tmp_path: Path, beekeeper: list[tuple[str, Any]], hivewood: list[tuple[str, Any]] = FIVE
) -> config.Config:
    """Hivewood and the beekeeper factory side by side (T08), each with its own export."""
    folders = {name: tmp_path / name for name in ("data", "hivewood", "beekeeper")}
    for folder in folders.values():
        folder.mkdir()
    for project, videos in (("hivewood", hivewood), ("beekeeper", beekeeper)):
        for video_id, shape in videos:
            vid = video_id if project == "hivewood" else f"bee{video_id}"
            doc = stats_doc(shape, vid, project=project)
            (folders[project] / f"{vid}.json").write_text(json.dumps(doc), encoding="utf-8")
    cfg = config.parse(TWO.format(**folders), repo_root=tmp_path / "repo")
    numbers.refresh(cfg)
    return cfg


def test_two_projects_read_side_by_side_and_findings_stay_per_project(tmp_path: Path) -> None:
    """T08: a weak finish is weak against its own project's median, never the other's.

    Pooled into one median, the five steady Hivewood curves would make all five factory
    curves a weak finish; per project the factory's own median is just as weak.
    """
    weak_five = [(f"weak{i}", curves.weak) for i in range(5)]
    steady = [(f"vidS{i}", curves.slide) for i in range(5)]
    cfg = _two(tmp_path, weak_five, hivewood=[*FIVE, *steady])
    run = findings.run(cfg, Recorded(), now=NOW)
    assert run.not_enough == {}
    assert {f["source"]["project"] for f in run.findings} == {"hivewood"}
    assert not any(f["source"]["video_id"].startswith("bee") for f in run.findings)
    assert len(run.findings) == 4
    only = findings.run(cfg, Recorded(), projects=["beekeeper"], now=NOW)
    assert only.findings == []


def test_a_project_under_five_videos_does_not_stop_the_other(tmp_path: Path) -> None:
    cfg = _two(tmp_path, FIVE[:3])
    run = findings.run(cfg, Recorded(), now=NOW)
    assert run.not_enough == {"beekeeper": 3}
    assert {f["source"]["project"] for f in run.findings} == {"hivewood"}
