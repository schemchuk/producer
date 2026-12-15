"""Load `config/projects.toml`: where the data clone is and what each project exports."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal, cast

Kind = Literal["his", "own"]
KINDS: tuple[Kind, ...] = ("his", "own")

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "config" / "projects.toml"
CONFIG_ENV = "PRODUCER_CONFIG"


class ConfigError(Exception):
    """The config is wrong or asks for something it does not have."""


@dataclass(frozen=True)
class Project:
    name: str
    kind: Kind
    stats: Path | None
    # The project's own weekly note (a file, or a folder of `*.md`), read by the plan (T21).
    note: Path | None = None
    # His project's live checkout and the checks a growth change must pass there (T24).
    checkout: Path | None = None
    checks: tuple[str, ...] = ()
    # The command, run in the checkout, that orders a new title and description (T25).
    edit: str = ""
    # The command, run in the checkout, that asks for his reply to a comment (T27).
    reply: str = ""
    # The day the project switched to the drawn look (T30); videos published from that day
    # (UTC) are drawn, older ones classic, whatever plan they name. Unset: by plan id.
    drawn_since: date | None = None

    def stats_dir(self) -> Path:
        """The project's `stats/v1` folder; fails clearly when it is not set or not there."""
        if self.stats is None:
            raise ConfigError(f"project {self.name!r} has no stats path in the config")
        if not self.stats.is_dir():
            raise ConfigError(f"project {self.name!r}: stats folder {self.stats} does not exist")
        return self.stats


@dataclass(frozen=True)
class Config:
    data: Path
    projects: tuple[Project, ...]
    # The director's live clone, read by the weekly block "Режисер" (T36). Unset: no block.
    director: Path | None = None

    def project(self, name: str) -> Project:
        for project in self.projects:
            if project.name == name:
                return project
        known = ", ".join(p.name for p in self.projects) or "none"
        raise ConfigError(f"unknown project {name!r} (known: {known})")


def _path(value: object, where: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}: a path must be a non-empty string")
    return Path(value).expanduser()


def _day(value: object, where: str) -> date | None:
    """A TOML date (`2026-12-11`) or the same as a string; None when not given."""
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ConfigError(f"{where}: must be a date, YYYY-MM-DD")


def _inside(path: Path, root: Path) -> bool:
    return path.resolve().is_relative_to(root.resolve())


def parse(text: str, repo_root: Path = REPO_ROOT) -> Config:
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"projects.toml is not valid TOML: {error}") from error

    data_table = raw.get("data")
    if not isinstance(data_table, dict) or "path" not in data_table:
        raise ConfigError("[data] path is missing")
    data = _path(data_table["path"], "[data] path")
    if _inside(data, repo_root):
        raise ConfigError(
            f"[data] path {data} is inside the public repo {repo_root}: data must stay private"
        )

    projects: list[Project] = []
    for index, item in enumerate(raw.get("project", [])):
        where = f"project #{index + 1}"
        if not isinstance(item, dict):
            raise ConfigError(f"{where}: must be a table")
        name = item.get("name")
        if not isinstance(name, str) or not name:
            raise ConfigError(f"{where}: name is missing")
        if any(p.name == name for p in projects):
            raise ConfigError(f"project {name!r} is listed twice")
        kind = item.get("kind")
        if kind not in KINDS:
            raise ConfigError(f"project {name!r}: kind must be one of {', '.join(KINDS)}")
        stats = _path(item["stats"], f"project {name!r} stats") if "stats" in item else None
        note = _path(item["note"], f"project {name!r} note") if "note" in item else None
        checkout = (
            _path(item["checkout"], f"project {name!r} checkout") if "checkout" in item else None
        )
        checks = item.get("checks", [])
        if not isinstance(checks, list) or not all(
            isinstance(c, str) and c.strip() for c in checks
        ):
            raise ConfigError(f"project {name!r}: checks must be a list of commands")
        edit = item.get("edit", "")
        if not isinstance(edit, str):
            raise ConfigError(f"project {name!r}: edit must be a command string")
        reply = item.get("reply", "")
        if not isinstance(reply, str):
            raise ConfigError(f"project {name!r}: reply must be a command string")
        drawn_since = _day(item.get("drawn_since"), f"project {name!r} drawn_since")
        projects.append(
            Project(
                name=name,
                kind=cast(Kind, kind),
                stats=stats,
                note=note,
                checkout=checkout,
                checks=tuple(checks),
                edit=edit.strip(),
                reply=reply.strip(),
                drawn_since=drawn_since,
            )  # fmt: skip
        )
    director_table = raw.get("director", {})
    if not isinstance(director_table, dict):
        raise ConfigError("[director] must be a table")
    director = (
        _path(director_table["clone"], "[director] clone") if "clone" in director_table else None
    )
    return Config(data=data, projects=tuple(projects), director=director)


def load(path: Path | None = None) -> Config:
    if path is None:
        path = Path(os.environ.get(CONFIG_ENV, DEFAULT_CONFIG))
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise ConfigError(f"config file {path} not found") from error
    return parse(text)
