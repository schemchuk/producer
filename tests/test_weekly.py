import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from brain.claude import ClaudeAuthError, Job

from curves import FIVE_SHAPES, stats_doc
from producer import config, weekly
from test_bot import FakeChat
from test_findings import Recorded

NOW = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)


def _git(path: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(path), *args], capture_output=True, text=True, check=True
    )
    return done.stdout


def _setup(tmp_path: Path, videos: int = 5) -> tuple[config.Config, Path]:
    """A data clone with a bare remote, and a stats folder with `videos` curves."""
    remote, data, stats = tmp_path / "remote.git", tmp_path / "data", tmp_path / "stats"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(data)], check=True)
    _git(data, "config", "user.email", "t@example.com")
    _git(data, "config", "user.name", "test")
    (data / ".gitignore").write_text("cache/\n", encoding="utf-8")
    _git(data, "add", ".")
    _git(data, "commit", "-q", "-m", "init")
    _git(data, "push", "-q", "origin", "HEAD")
    stats.mkdir()
    for video_id, shape in FIVE_SHAPES[:videos]:
        (stats / f"{video_id}.json").write_text(json.dumps(stats_doc(shape, video_id)), "utf-8")
    text = f'[data]\npath = "{data}"\n[[project]]\nname = "sample-project"\nkind = "his"\n'
    text += f'stats = "{stats}"\n'
    return config.parse(text, repo_root=tmp_path / "repo"), remote


def test_a_run_reports_findings_and_pushes_the_file(tmp_path: Path) -> None:
    cfg, remote = _setup(tmp_path)
    outcome = weekly.run(cfg, Recorded(), now=NOW)
    assert outcome.ok
    assert outcome.text.startswith("Відстань до грошей:\nsample-project: до монетизації")
    assert "\n\nЯкість відео за тиждень." in outcome.text
    assert "sample-project: прочитав 5 відео." in outcome.text
    assert "Знахідок: 4, усі передано режисеру." in outcome.text
    assert "Перегляди за виглядом, sample-project: класичний 5, мальований 0." in outcome.text
    assert "• vid0000000E 4.5–5.5 с, репліка l2: падіння на межі (впевненість висока)" in (
        outcome.text
    )
    assert "findings/2026-12-07.json" in _git(remote, "ls-tree", "-r", "--name-only", "HEAD")
    assert _git(cfg.data, "status", "--short") == ""


def test_too_few_videos_says_so_and_needs_no_model(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, videos=2)
    asker = Recorded()
    outcome = weekly.run(cfg, asker, now=NOW)
    assert outcome.ok and asker.tasks == []
    assert "sample-project: замало даних (2 відео з кривою утримання, треба 5)." in outcome.text
    assert "Знахідок нема." in outcome.text


class LoggedOut:
    def ask(self, job: Job, task: str) -> dict[str, object]:
        raise ClaudeAuthError()


def test_a_failed_run_still_reports_why(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path)
    outcome = weekly.run(cfg, LoggedOut(), now=NOW)
    assert not outcome.ok
    assert "не відбулася" in outcome.text and "/login" in outcome.text


def test_main_sends_the_report_to_telegram(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg, _ = _setup(tmp_path, videos=2)
    path = tmp_path / "projects.toml"
    path.write_text(
        f'[data]\npath = "{cfg.data}"\n[[project]]\nname = "sample-project"\nkind = "his"\n'
        f'stats = "{cfg.projects[0].stats}"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv(config.CONFIG_ENV, str(path))
    chat = FakeChat()
    assert weekly.main(chat, Recorded()) == 0
    [(text, buttons)] = chat.sent
    assert text.startswith("Відстань до грошей:") and buttons is None
    assert "Якість відео за тиждень." in text


def _in_the_month(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import date

    from producer import learning

    month = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
    monkeypatch.setattr(learning, "load", lambda path=learning.PERIOD_FILE: month)


def test_in_the_learning_month_the_report_is_only_working(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _in_the_month(monkeypatch)
    cfg, remote = _setup(tmp_path)
    outcome = weekly.run(cfg, Recorded(), now=NOW)
    assert outcome.ok and outcome.kind == "working"
    assert (
        "\n\nПрацюю, вчуся: день 5 з 31.\n"
        "Якість відео: прочитав 5 відео, знахідок 4, усі в режисера.\n"
        "Ринок: карток 0, нових за тиждень 0.\n"
    ) in outcome.text
    # The views by look are numbers, not a finding: they ride in the month's message too.
    assert "Перегляди за виглядом, sample-project: класичний 5, мальований 0." in outcome.text
    assert "findings/2026-12-07.json" in _git(remote, "ls-tree", "-r", "--name-only", "HEAD")


def test_a_failed_run_in_the_month_is_a_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _in_the_month(monkeypatch)
    cfg, _ = _setup(tmp_path)
    outcome = weekly.run(cfg, LoggedOut(), now=NOW)
    assert (outcome.ok, outcome.kind) == (False, "request")


def test_the_report_carries_the_director_block(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path)
    clone = tmp_path / "director"
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    _git(clone, "-c", "user.email=t@example.com", "-c", "user.name=test", "commit", "-q",
         "--allow-empty", "-m", "init")  # fmt: skip
    cfg = config.Config(data=cfg.data, projects=cfg.projects, director=clone)
    outcome = weekly.run(cfg, Recorded(), now=NOW)
    assert "Режисер за тиждень: уроків збережено 0, відкинуто 0, відкочено 0." in outcome.text
    assert "Збережених уроків за тиждень нема." in outcome.text


def test_the_daily_run_pushes_findings_and_sends_nothing(tmp_path: Path) -> None:
    cfg, remote = _setup(tmp_path)
    assert weekly.daily(cfg, Recorded(), now=NOW) is None
    assert "findings/2026-12-07.json" in _git(remote, "ls-tree", "-r", "--name-only", "HEAD")
    assert "daily findings" in _git(remote, "log", "-1", "--format=%s")
    assert _git(cfg.data, "status", "--short") == ""


def test_the_daily_run_names_a_failure(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path)

    class Broken(Recorded):
        def ask(self, job: Job, task: str) -> dict[str, object]:
            raise ClaudeAuthError()

    problem = weekly.daily(cfg, Broken(), now=NOW)
    assert problem == (str(ClaudeAuthError()) or "ClaudeAuthError")
    assert not (cfg.data / "findings").exists()
