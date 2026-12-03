from pathlib import Path

import pytest

from producer import config
from producer.cli import main

GOOD = """
[data]
path = "{data}"

[[project]]
name = "hivewood"
kind = "his"
stats = "{stats}"

[[project]]
name = "beekeeper"
kind = "his"
"""


def _good(tmp_path: Path) -> str:
    return GOOD.format(data=tmp_path / "data", stats=tmp_path / "stats")


def test_config_loads(tmp_path: Path) -> None:
    cfg = config.parse(_good(tmp_path), repo_root=tmp_path / "repo")
    assert cfg.data == tmp_path / "data"
    assert [p.name for p in cfg.projects] == ["hivewood", "beekeeper"]
    assert cfg.project("hivewood").stats == tmp_path / "stats"
    assert cfg.project("beekeeper").stats is None


def test_home_is_expanded(tmp_path: Path) -> None:
    text = '[data]\npath = "~/producer-data"\n'
    cfg = config.parse(text, repo_root=tmp_path)
    assert cfg.data == Path.home() / "producer-data"


def test_unknown_project_fails_clearly(tmp_path: Path) -> None:
    cfg = config.parse(_good(tmp_path), repo_root=tmp_path / "repo")
    with pytest.raises(config.ConfigError, match="unknown project 'nope'.*hivewood, beekeeper"):
        cfg.project("nope")


def test_missing_stats_path_fails_clearly(tmp_path: Path) -> None:
    cfg = config.parse(_good(tmp_path), repo_root=tmp_path / "repo")
    with pytest.raises(config.ConfigError, match="'beekeeper' has no stats path"):
        cfg.project("beekeeper").stats_dir()
    with pytest.raises(config.ConfigError, match="does not exist"):
        cfg.project("hivewood").stats_dir()
    (tmp_path / "stats").mkdir()
    assert cfg.project("hivewood").stats_dir() == tmp_path / "stats"


def test_data_inside_public_repo_fails(tmp_path: Path) -> None:
    text = GOOD.format(data=tmp_path / "repo" / "data", stats=tmp_path / "stats")
    with pytest.raises(config.ConfigError, match="inside the public repo"):
        config.parse(text, repo_root=tmp_path / "repo")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not toml [", "not valid TOML"),
        ('[[project]]\nname = "x"\nkind = "his"\n', r"\[data\] path is missing"),
        ('[data]\npath = ""\n', "non-empty string"),
        ('[data]\npath = "/d"\n[[project]]\nkind = "his"\n', "name is missing"),
        ('[data]\npath = "/d"\n[[project]]\nname = "x"\nkind = "theirs"\n', "kind must be"),
        (
            '[data]\npath = "/d"\n[[project]]\nname = "x"\nkind = "his"\n'
            '[[project]]\nname = "x"\nkind = "own"\n',
            "listed twice",
        ),
    ],
)
def test_bad_config_fails_clearly(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(config.ConfigError, match=message):
        config.parse(text, repo_root=tmp_path)


def test_missing_file_fails_clearly(tmp_path: Path) -> None:
    with pytest.raises(config.ConfigError, match="not found"):
        config.load(tmp_path / "absent.toml")


def test_repo_config_is_valid() -> None:
    cfg = config.load(config.DEFAULT_CONFIG)
    assert {p.name for p in cfg.projects} >= {"hivewood", "beekeeper"}


def test_projects_command_lists_projects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    file = tmp_path / "projects.toml"
    file.write_text(_good(tmp_path), encoding="utf-8")
    monkeypatch.setenv(config.CONFIG_ENV, str(file))
    assert main(["projects"]) == 0
    out = capsys.readouterr().out
    assert "hivewood [his] stats:" in out and "(not there yet)" in out
    assert "beekeeper [his] no stats export yet" in out


def test_projects_command_reports_bad_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(config.CONFIG_ENV, str(tmp_path / "absent.toml"))
    assert main(["projects"]) == 2
    assert "config error" in capsys.readouterr().err
