"""Launching a channel (T14): the dry run plans, nothing is created without "так"."""

import tomllib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from producer import bot, launch
from test_bot import FakeChat

NOW = datetime(2027, 1, 5, 9, 0, tzinfo=UTC)
ID = "channel-wild-tales"
PAGE = "Пропозиція каналу: Wild Tales\n\n## Ніша і мова\nІсторії тварин.\n"


class FakeGh:
    """Records every command; repos and PRs that exist are listed up front."""

    def __init__(self, repos: Sequence[str] = (), pr: str = "") -> None:
        self.calls: list[list[str]] = []
        self.repos = set(repos)
        self.pr = pr
        self.pushed: dict[str, dict[str, str]] = {}

    def __call__(self, args: Sequence[str], cwd: Path | None = None) -> str:
        args = list(args)
        self.calls.append(args)
        if args[:3] == ["gh", "repo", "view"]:
            if args[3] not in self.repos:
                raise launch.LaunchError("not found")
        elif args[:3] == ["gh", "repo", "create"]:
            self.repos.add(args[3])
        elif args[:3] == ["gh", "repo", "clone"]:
            folder = Path(args[4])
            (folder / ".git").mkdir(parents=True)
            if args[3] == launch.POSTPILOT:
                (folder / "config").mkdir()
                (folder / "config" / "projects.toml").write_text("[projects.a]\nrepo = 'x/a'\n")
        elif args[:3] == ["gh", "pr", "list"]:
            return self.pr
        elif args[:3] == ["gh", "pr", "create"]:
            return "https://github.com/schemchuk/postpilot/pull/1\n"
        elif args[:2] == ["git", "status"]:
            return "" if cwd and (cwd / ".pushed").exists() else " M file\n"
        elif args[:2] == ["git", "push"] and cwd:
            (cwd / ".pushed").touch()
            self.pushed[cwd.name] = {
                str(p.relative_to(cwd)): p.read_text(encoding="utf-8")
                for p in cwd.rglob("*")
                if p.is_file() and ".git" not in p.parts
            }
        return ""

    def created(self) -> list[str]:
        return [c[3] for c in self.calls if c[:3] == ["gh", "repo", "create"]]


def _data(tmp_path: Path, status: str | None = bot.YES) -> Path:
    data = tmp_path / "data"
    (data / "proposals").mkdir(parents=True)
    (data / "proposals" / f"2027-01-01-{ID}.md").write_text(PAGE, encoding="utf-8")
    if status is not None:
        with bot.Store(data).edit() as items:
            items[ID] = bot.Proposal(ID, PAGE, 7, "2027-01-01T09:00:00Z", status)
    return data


def _run(data: Path, gh: FakeGh, chat: FakeChat, tmp_path: Path) -> launch.State:
    _, state = launch.run(data, ID, chat, NOW, gh, tmp_path / "channels")
    return state


def test_dry_run_plans_repos_and_steps_and_creates_nothing(tmp_path: Path) -> None:
    data = _data(tmp_path, status=None)  # written, not yet sent
    found = launch.find(data, ID)
    plan = launch.plan(found, "2027-01-05", tmp_path / "channels")
    assert found.status == "draft"
    assert [s.id for s in plan.steps] == [
        "code-repo",
        "release-repo",
        "brain",
        "youtube-channel",
        "youtube-token",
        "postpilot-pr",
        "postpilot-ok",
    ]
    assert plan.values["code_repo"] == "schemchuk/channel-wild-tales"
    assert plan.values["release_repo"] == "schemchuk/wild-tales"
    assert "schemchuk/channel-wild-tales" in plan.steps[0].text
    assert all(s.link for s in plan.steps if s.who == "him")  # one direct link each
    assert not (data / launch.LAUNCHES).exists()
    assert not (tmp_path / "channels").exists()


@pytest.mark.parametrize("status", [None, "open", bot.NO])
def test_nothing_is_created_without_his_yes(tmp_path: Path, status: str | None) -> None:
    data, gh, chat = _data(tmp_path, status), FakeGh(), FakeChat()
    with pytest.raises(launch.LaunchError):
        _run(data, gh, chat, tmp_path)
    with pytest.raises(launch.LaunchError):
        launch.done(data, ID, "brain", NOW)
    assert gh.calls == [] and chat.sent == []


def test_after_yes_repos_are_made_and_his_first_step_goes_out(tmp_path: Path) -> None:
    data, gh, chat = _data(tmp_path), FakeGh(), FakeChat()
    state = _run(data, gh, chat, tmp_path)
    assert gh.created() == ["schemchuk/channel-wild-tales", "schemchuk/wild-tales"]
    private = next(
        c for c in gh.calls if c[:4] == ["gh", "repo", "create", "schemchuk/channel-wild-tales"]
    )
    public = next(c for c in gh.calls if c[:4] == ["gh", "repo", "create", "schemchuk/wild-tales"])
    assert "--private" in private and "--public" in public
    seeded = gh.pushed["wild-tales"]
    assert seeded["BRIEF.md"] == PAGE
    assert "schemchuk/wild-tales" in seeded["CLAUDE.md"]
    assert ID in seeded["docs/STATUS.md"]
    assert set(state.done) == {"code-repo", "release-repo"}
    assert list(state.sent) == ["brain"]
    assert len(chat.sent) == 1 and "https://" in chat.sent[0][0]
    assert [row[0][0] for row in chat.sent[0][1] or []] == list(launch.STEP_ANSWERS)  # T44


def test_a_rerun_creates_nothing_twice_and_sends_his_step_once(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    _run(data, FakeGh(), chat, tmp_path)
    again = FakeGh(repos=["schemchuk/channel-wild-tales", "schemchuk/wild-tales"])
    _run(data, again, chat, tmp_path)
    assert again.calls == [] and len(chat.sent) == 1


def test_his_steps_go_one_by_one_then_the_postpilot_pr(tmp_path: Path) -> None:
    data, gh, chat = _data(tmp_path), FakeGh(), FakeChat()
    _run(data, gh, chat, tmp_path)
    with pytest.raises(launch.LaunchError, match="producer's step"):
        launch.done(data, ID, "code-repo", NOW)
    for step in ("brain", "youtube-channel", "youtube-token"):
        launch.done(data, ID, step, NOW)
        state = _run(data, gh, chat, tmp_path)
    assert state.done["postpilot-pr"] == "https://github.com/schemchuk/postpilot/pull/1"
    assert list(state.sent) == ["brain", "youtube-channel", "youtube-token", "postpilot-ok"]
    assert len(chat.sent) == 4
    registered = tomllib.loads(gh.pushed["postpilot"]["config/projects.toml"])
    project = registered["projects"]["wild-tales"]
    assert project["repo"] == "schemchuk/wild-tales"
    assert project["approval"] == "tap" and project["channels"] == ["youtube-wild-tales"]
    account = registered["accounts"]["youtube-wild-tales"]
    assert account["network"] == "youtube" and "{date}" in account["default_title"]
    assert registered["projects"]["a"] == {"repo": "x/a"}  # the others stay


def test_an_open_postpilot_pr_is_not_opened_again(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    state = launch.State(data, ID)
    state.done.update({"brain": "x", "youtube-channel": "x", "youtube-token": "x"})
    state.save()
    gh = FakeGh(["schemchuk/channel-wild-tales", "schemchuk/wild-tales"], pr="https://pr/9\n")
    state = _run(data, gh, chat, tmp_path)
    assert state.done["postpilot-pr"] == "https://pr/9"
    assert not any(c[:3] == ["gh", "pr", "create"] for c in gh.calls)


def test_a_proposal_with_a_long_slug_or_no_name_is_refused(tmp_path: Path) -> None:
    long = bot.Proposal("channel-" + "a" * 31, PAGE, 1, "")
    with pytest.raises(launch.LaunchError, match="slug"):
        launch.plan(long, "2027-01-05")
    nameless = bot.Proposal(ID, "## Ніша\n", 1, "")
    with pytest.raises(launch.LaunchError, match="name"):
        launch.plan(nameless, "2027-01-05")


def test_cli_dry_run_prints_the_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from producer import config
    from producer.cli import main

    data = _data(tmp_path, status=None)
    conf = tmp_path / "projects.toml"
    conf.write_text(f'[data]\npath = "{data}"\n', encoding="utf-8")
    monkeypatch.setenv(config.CONFIG_ENV, str(conf))
    assert main(["launch", ID, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "plan only, nothing is created" in out
    assert "[todo] code-repo (producer)" in out and "[todo] postpilot-ok (him)" in out
    assert not (data / launch.LAUNCHES).exists()
