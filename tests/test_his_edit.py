"""Order a new title and description in his project, and undo it (T25, ADR 014, AC14)."""

import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from producer import config, grow, his, his_edit, numbers
from test_bot import FakeChat

NOW = datetime(2027, 3, 1, 10, 0, tzinfo=UTC)
VIDEO = numbers.Video(
    "hivewood", "7AIAALfqXxo", "003-20261202", None, "2026-12-02T20:19:56Z", 412, 61.5, "ok"
)
BRIEF = "Promise the alarm-clock gag in the title; reach people who garden on Saturdays."


class Project:
    """The project's edit command: answers with the tag it would release, keeps every call."""

    def __init__(self, answer: str = "edit/003-20261202-1", code: int = 0, err: str = "") -> None:
        self.answer, self.code, self.err = answer, code, err
        self.calls: list[tuple[list[str], Path]] = []

    def __call__(self, command: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append((command, kw["cwd"]))
        return subprocess.CompletedProcess(command, self.code, self.answer + "\n", self.err)


def _cfg(tmp_path: Path, edit: str = ".venv/bin/hivewood repack") -> config.Config:
    project = config.Project(
        "hivewood", "his", None, checkout=tmp_path / "hivewood", checks=("true",), edit=edit
    )
    return config.Config(data=tmp_path / "data", projects=(project,))


@pytest.fixture(autouse=True)
def _cached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(numbers, "videos", lambda cfg, project=None: [VIDEO])


def test_order_sends_only_a_brief_and_the_numbers(tmp_path: Path) -> None:
    cfg, chat, run = _cfg(tmp_path), FakeChat(), Project()
    action = his_edit.order(cfg, "hivewood", "7AIAALfqXxo", f"  {BRIEF} ", chat, NOW, run)

    command, cwd = run.calls[0]
    assert cwd == tmp_path / "hivewood"
    assert command[:3] == [".venv/bin/hivewood", "repack", "003-20261202"]
    assert command[3:5] == ["--brief", BRIEF]
    assert command[5] == "--reason" and "412 views, 61.5% watched" in command[6]
    assert len(command) == 7  # never a title or a description of the producer's own
    assert (action.id, action.field, action.new, action.status) == (
        "his-0001", "edit", "edit/003-20261202-1", grow.DONE,
    )  # fmt: skip
    assert grow.Log(cfg.data).all()[0].why.endswith(f"Brief: {BRIEF}")
    text = chat.sent[-1][0]
    assert "412 views" in text and "producer undo his-0001" in text and BRIEF in text


@pytest.mark.parametrize("brief", ["", " ", "x" * 301])
def test_a_brief_is_an_aim_of_at_most_300_characters(tmp_path: Path, brief: str) -> None:
    run = Project()
    with pytest.raises(his.ApplyError, match="brief"):
        his_edit.order(_cfg(tmp_path), "hivewood", "7AIAALfqXxo", brief, FakeChat(), NOW, run)
    assert run.calls == []


def test_unknown_video_or_no_edit_command_is_refused(tmp_path: Path) -> None:
    with pytest.raises(his.ApplyError, match="no such video"):
        his_edit.order(_cfg(tmp_path), "hivewood", "nope", BRIEF, FakeChat(), NOW, Project())
    with pytest.raises(his.ApplyError, match="edit command"):
        his_edit.order(_cfg(tmp_path, ""), "hivewood", "7AIAALfqXxo", BRIEF, FakeChat(), NOW)


def test_a_refusal_of_the_project_is_said_and_nothing_logged(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    run = Project("", 1, "hivewood repack: 003-20261202: an edit is still open; wait for it")
    with pytest.raises(his.ApplyError, match="still open"):
        his_edit.order(cfg, "hivewood", "7AIAALfqXxo", BRIEF, FakeChat(), NOW, run)
    assert grow.Log(cfg.data).all() == []


def test_an_answer_that_is_not_an_edit_tag_is_refused(tmp_path: Path) -> None:
    with pytest.raises(his.ApplyError, match="not edit"):
        his_edit.order(
            _cfg(tmp_path), "hivewood", "7AIAALfqXxo", BRIEF, FakeChat(), NOW, Project("reel/x")
        )


def test_undo_asks_the_project_to_put_back_that_edit(tmp_path: Path) -> None:
    cfg, chat = _cfg(tmp_path), FakeChat()
    his_edit.order(cfg, "hivewood", "7AIAALfqXxo", BRIEF, chat, NOW, Project())
    run = Project("edit/003-20261202-2")
    action = grow.Log(cfg.data).all()[0]
    done = his_edit.undo(cfg, action, chat, NOW, run)

    command = run.calls[0][0]
    assert command[2:] == ["003-20261202", "--undo", "1", "--reason", "undo of his-0001"]
    assert (done.status, done.revert_pr) == (grow.UNDONE, "edit/003-20261202-2")
    assert "edit/003-20261202-2" in chat.sent[-1][0]
    with pytest.raises(his.ApplyError, match="only a done order"):
        his_edit.undo(cfg, grow.Log(cfg.data).all()[0], chat, NOW, run)


def test_producer_undo_routes_an_edit_to_the_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg, chat = _cfg(tmp_path), FakeChat()
    his_edit.order(cfg, "hivewood", "7AIAALfqXxo", BRIEF, chat, NOW, Project())
    seen: list[str] = []

    def undo(c: config.Config, a: grow.Action, ch: object, n: datetime) -> grow.Action:
        seen.append(a.id)
        return a

    monkeypatch.setattr(his_edit, "undo", undo)
    his.undo(cfg, None, "his-0001", chat, None, NOW, tmp_path)  # type: ignore[arg-type]
    assert seen == ["his-0001"]


def test_config_reads_the_edit_command(tmp_path: Path) -> None:
    text = (
        f'[data]\npath = "{tmp_path / "d"}"\n[[project]]\nname = "hivewood"\nkind = "his"\n'
        'edit = " .venv/bin/hivewood repack "\n'
    )
    assert config.parse(text).project("hivewood").edit == ".venv/bin/hivewood repack"
    with pytest.raises(config.ConfigError, match="edit must be"):
        config.parse(text.replace('" .venv/bin/hivewood repack "', "3"))
