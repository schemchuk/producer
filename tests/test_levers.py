"""The lever map of his projects (T19, ADR 013)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from producer import levers
from producer.cli import main

GROUPS = ["script", "schedule", "format", "packaging", "platforms"]


def _lever(lever_id: str, group: str, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": lever_id,
        "group": group,
        "what": "something that moves promotion",
        "place": {"file": "src/demo.py", "key": "VALUE", "in_code": True},
        "range": {"min": 1, "max": 3, "unit": "s"},
        "words": False,
    }
    return base | extra


def _doc() -> dict[str, Any]:
    return {
        "groups": GROUPS,
        "projects": {
            "demo": {
                "repo": "owner/demo",
                "shared_channel": False,
                "levers": [_lever(f"lever-{g}", g) for g in GROUPS],
            }
        },
    }


def test_the_real_map_loads_and_covers_both_projects() -> None:
    lever_map = levers.load()
    assert set(lever_map.projects) == {"hivewood", "beekeeper"}
    for project in lever_map.projects.values():
        assert {lever.group for lever in project.levers} == set(lever_map.groups)
    assert lever_map.project("beekeeper").shared_channel
    assert not lever_map.project("hivewood").shared_channel


def test_on_the_real_map_titles_and_covers_are_briefs_only() -> None:
    for project in levers.load().projects.values():
        for lever_id in ("title", "cover", "description", "hook"):
            assert project.lever(lever_id).words, f"{project.name} {lever_id}"


def test_a_sample_map_loads() -> None:
    lever_map = levers.parse(_doc())
    assert lever_map.project("demo").lever("lever-script").range_text() == "1..3 s"


@pytest.mark.parametrize("field", ["place", "range"])
def test_a_lever_without_place_or_range_fails(field: str) -> None:
    doc = _doc()
    del doc["projects"]["demo"]["levers"][0][field]
    with pytest.raises(levers.LeverError, match=f"{field} is missing"):
        levers.parse(doc)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"place": {"file": "src/demo.py"}}, "place needs file and key"),
        ({"place": {"file": "../other/x.py", "key": "K"}}, "relative to its repo"),
        ({"range": {"min": 5, "max": 1}}, "above max"),
        ({"range": {"min": 1}}, "needs numbers min and max"),
        ({"range": {"min": "6", "max": "7", "unit": "time"}}, "HH:MM"),
        ({"range": {"choices": []}}, "non-empty list"),
        ({"range": {"brief": "the hook's length"}}, "only for a lever with words: true"),
        ({"range": {"min": 1, "max": 3, "total": 100}}, "unknown range field"),
        ({"range": {"min": 1, "max": 3, "choices": [1]}}, "exactly one of"),
        ({"now": 9}, "outside its range"),
        ({"now": {"min": 1, "max": 9}}, "outside its range"),
        ({"words": "yes"}, "words must be true or false"),
        ({"group": "mood"}, "group must be one of"),
        ({"colour": "red"}, "unknown field"),
    ],
)
def test_a_wrong_lever_fails(change: dict[str, Any], message: str) -> None:
    doc = _doc()
    doc["projects"]["demo"]["levers"][0] |= change
    with pytest.raises(levers.LeverError, match=message):
        levers.parse(doc)


def test_values_inside_their_range_pass() -> None:
    doc = _doc()
    items = doc["projects"]["demo"]["levers"]
    items[0] |= {"now": {"min": 1, "max": 3}}
    items[1] |= {"range": {"min": "06:00", "max": "22:00", "unit": "time"}, "now": "18:00"}
    items[2] |= {"range": {"choices": [0, 1, 2]}, "now": [1, 2]}
    items[3] |= {"range": {"brief": "length and shape only"}, "words": True}
    levers.parse(doc)


def test_a_project_without_a_group_fails() -> None:
    doc = _doc()
    doc["projects"]["demo"]["levers"].pop()
    with pytest.raises(levers.LeverError, match="no lever for group"):
        levers.parse(doc)


def test_a_lever_id_twice_fails() -> None:
    doc = _doc()
    items = doc["projects"]["demo"]["levers"]
    items.append(copy.deepcopy(items[0]))
    with pytest.raises(levers.LeverError, match="used twice"):
        levers.parse(doc)


def test_missing_places_are_named(tmp_path: Path) -> None:
    project = levers.parse(_doc()).project("demo")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "demo.py").write_text("VALUE = 2\n")
    assert levers.missing_places(project, tmp_path) == []
    (tmp_path / "src" / "demo.py").write_text("OTHER = 2\n")
    assert levers.missing_places(project, tmp_path)[0].endswith("VALUE not in demo.py")


def test_cli_lists_the_map(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                           capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    path = tmp_path / "levers.yaml"
    path.write_text(yaml.safe_dump(_doc()))
    monkeypatch.setattr(levers, "load", lambda: levers.parse(_doc()))
    config = tmp_path / "projects.toml"
    config.write_text(f'[data]\npath = "{tmp_path / "data"}"\n')
    monkeypatch.setenv("PRODUCER_CONFIG", str(config))
    assert main(["his", "levers"]) == 0
    out = capsys.readouterr().out
    assert "lever-script" in out and "places not checked" in out
