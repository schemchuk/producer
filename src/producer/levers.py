"""The lever map of his projects (T19, ADR 013): `knowledge/his/levers.yaml`.

Each project names every lever that moves its promotion: where it lives now, the range the
producer may move it in, and whether a change is only a brief to the project's writer job
(`words: true`). `load` refuses a map with a lever that has no place or no range, a value
outside its range, or a project that leaves out a group.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from producer.config import REPO_ROOT

MAP_FILE = REPO_ROOT / "knowledge" / "his" / "levers.yaml"
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FIELDS = {"id", "group", "what", "place", "range", "words", "now", "his_ok"}


class LeverError(Exception):
    """The lever map is wrong."""


@dataclass(frozen=True)
class Place:
    file: str
    key: str
    in_code: bool = False
    repo: str | None = None  # another project's repo; None: the project's own

    def __str__(self) -> str:
        where = f"{self.repo}:" if self.repo else ""
        return f"{where}{self.file} [{self.key}]{' (in code)' if self.in_code else ''}"


@dataclass(frozen=True)
class Lever:
    id: str
    group: str
    what: str
    place: Place
    range: dict[str, Any]
    words: bool
    now: Any = None
    his_ok: bool = False

    def range_text(self) -> str:
        r = self.range
        if "brief" in r:
            return f"brief: {r['brief']}"
        if "choices" in r:
            return "one or more of " + ", ".join(str(c) for c in r["choices"])
        return f"{r['min']}..{r['max']} {r.get('unit', '')}".strip()


@dataclass(frozen=True)
class ProjectLevers:
    name: str
    repo: str
    shared_channel: bool
    levers: tuple[Lever, ...]

    def lever(self, lever_id: str) -> Lever:
        for lever in self.levers:
            if lever.id == lever_id:
                return lever
        raise LeverError(f"{self.name}: no lever {lever_id!r}")


@dataclass(frozen=True)
class LeverMap:
    groups: tuple[str, ...]
    projects: dict[str, ProjectLevers]

    def project(self, name: str) -> ProjectLevers:
        try:
            return self.projects[name]
        except KeyError:
            raise LeverError(f"no levers for project {name!r}") from None


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _check_range(where: str, value: Any, words: bool) -> dict[str, Any]:
    if not isinstance(value, dict) or not value:
        raise LeverError(f"{where}: range is missing")
    kinds = [k for k in ("brief", "choices", "min") if k in value]
    if len(kinds) != 1:
        raise LeverError(f"{where}: range needs exactly one of min/max, choices or brief")
    allowed = {"min": {"min", "max", "unit"}, "choices": {"choices"}, "brief": {"brief"}}
    extra = set(value) - allowed[kinds[0]]
    if extra:
        raise LeverError(f"{where}: unknown range field(s) {', '.join(sorted(map(str, extra)))}")
    if "brief" in value:
        if not words:
            raise LeverError(f"{where}: a brief range is only for a lever with words: true")
        if not isinstance(value["brief"], str) or not value["brief"].strip():
            raise LeverError(f"{where}: brief must be text")
    elif "choices" in value:
        if not isinstance(value["choices"], list) or not value["choices"]:
            raise LeverError(f"{where}: choices must be a non-empty list")
    else:
        low: Any = value.get("min")
        high: Any = value.get("max")
        if value.get("unit") == "time":
            if not all(isinstance(v, str) and _TIME.match(v) for v in (low, high)):
                raise LeverError(f"{where}: a time range needs min and max as HH:MM")
        elif not (_number(low) and _number(high)):
            raise LeverError(f"{where}: range needs numbers min and max")
        if low > high:
            raise LeverError(f"{where}: range min {low} is above max {high}")
    return value


def inside(r: dict[str, Any], value: Any) -> bool:
    """Is `value` (one value, a list of choices, or a {min, max} pair) inside range `r`?"""
    if "brief" in r:
        return True
    if "choices" in r:
        values = value if isinstance(value, list) else [value]
        return bool(values) and all(v in r["choices"] for v in values)
    if isinstance(value, dict):
        if set(value) != {"min", "max"}:
            return False
        return inside(r, value["min"]) and inside(r, value["max"]) and value["min"] <= value["max"]
    if r.get("unit") == "time":
        return isinstance(value, str) and bool(_TIME.match(value)) and r["min"] <= value <= r["max"]
    return _number(value) and r["min"] <= value <= r["max"]


def _place(where: str, value: Any) -> Place:
    if not isinstance(value, dict):
        raise LeverError(f"{where}: place is missing")
    file, key = value.get("file"), value.get("key")
    if not isinstance(file, str) or not file.strip() or not isinstance(key, str) or not key:
        raise LeverError(f"{where}: place needs file and key")
    if Path(file).is_absolute() or ".." in Path(file).parts:
        raise LeverError(f"{where}: place file must be relative to its repo")
    repo = value.get("repo")
    if repo is not None and not isinstance(repo, str):
        raise LeverError(f"{where}: place repo must be owner/name")
    return Place(file, key, bool(value.get("in_code", False)), repo)


def _lever(where: str, raw: Any, groups: tuple[str, ...]) -> Lever:
    if not isinstance(raw, dict):
        raise LeverError(f"{where}: a lever must be a mapping")
    unknown = set(raw) - FIELDS
    if unknown:
        raise LeverError(f"{where}: unknown field(s) {', '.join(sorted(unknown))}")
    lever_id = raw.get("id")
    if not isinstance(lever_id, str) or not _ID.match(lever_id):
        raise LeverError(f"{where}: id must be kebab-case")
    where = f"{where} {lever_id}"
    if raw.get("group") not in groups:
        raise LeverError(f"{where}: group must be one of {', '.join(groups)}")
    if not isinstance(raw.get("what"), str) or not raw["what"].strip():
        raise LeverError(f"{where}: what is missing")
    if not isinstance(raw.get("words"), bool):
        raise LeverError(f"{where}: words must be true or false")
    place = _place(where, raw.get("place"))
    rng = _check_range(where, raw.get("range"), raw["words"])
    now = raw.get("now")
    if now is not None and not inside(rng, now):
        raise LeverError(f"{where}: now {now!r} is outside its range")
    return Lever(
        lever_id, raw["group"], raw["what"].strip(), place, rng, raw["words"], now,
        bool(raw.get("his_ok", False)),
    )  # fmt: skip


def parse(doc: Any) -> LeverMap:
    if not isinstance(doc, dict) or not isinstance(doc.get("projects"), dict):
        raise LeverError("the map needs groups and projects")
    groups = doc.get("groups")
    if not isinstance(groups, list) or not groups or not all(isinstance(g, str) for g in groups):
        raise LeverError("groups must be a list of names")
    names = tuple(groups)
    projects: dict[str, ProjectLevers] = {}
    for name, raw in doc["projects"].items():
        if not isinstance(raw, dict) or not isinstance(raw.get("levers"), list):
            raise LeverError(f"{name}: needs repo, shared_channel and levers")
        if not isinstance(raw.get("repo"), str) or not isinstance(raw.get("shared_channel"), bool):
            raise LeverError(f"{name}: needs repo and shared_channel (true or false)")
        items = tuple(_lever(name, item, names) for item in raw["levers"])
        ids = [lever.id for lever in items]
        twice = sorted({i for i in ids if ids.count(i) > 1})
        if twice:
            raise LeverError(f"{name}: lever id(s) used twice: {', '.join(twice)}")
        missing = [g for g in names if g not in {lever.group for lever in items}]
        if missing:
            raise LeverError(f"{name}: no lever for group(s) {', '.join(missing)}")
        projects[name] = ProjectLevers(name, raw["repo"], raw["shared_channel"], items)
    return LeverMap(names, projects)


@cache
def load(path: Path = MAP_FILE) -> LeverMap:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise LeverError(f"{path}: cannot read: {error}") from error
    return parse(doc)


def missing_places(project: ProjectLevers, root: Path) -> list[str]:
    """Levers whose place is not found in the project's local checkout `root`.

    A file with `<id>` stands for any episode; every part of the key (split on ", ") must
    appear in the file's text (a dotted key by its last part). Places in another project's
    repo are not checked here.
    """
    problems = []
    for lever in project.levers:
        place = lever.place
        if place.repo and place.repo != project.repo:
            continue
        files = sorted(root.glob(place.file.replace("<id>", "*")))
        if not files:
            problems.append(f"{lever.id}: {place.file} not found")
            continue
        text = files[-1].read_text(encoding="utf-8", errors="replace")
        parts = place.key.split(", ")
        absent = [p for p in parts if p not in text and p.rsplit(".", 1)[-1] not in text]
        if absent:
            problems.append(f"{lever.id}: {', '.join(absent)} not in {files[-1].name}")
    return problems


# --- the value a lever has now, read from its project's file (T24) ------------------------


def get(doc: Any, key: str) -> Any:
    """The value at a dotted key of a parsed YAML document."""
    node = doc
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise LeverError(f"key {key!r} is not in the file")
        node = node[part]
    return node


def keys(lever: Lever) -> list[str]:
    """The lever's keys in its file: one, or two for a {min, max} pair."""
    return [k.strip() for k in lever.place.key.split(",")]


def now_of(lever: Lever, values: dict[str, Any]) -> Any:
    """The lever's value from its keys' values: a {min, max} pair for two keys."""
    names = keys(lever)
    if len(names) == 2:
        return {"min": values[names[0]], "max": values[names[1]]}
    return values[names[0]]


def current(lever: Lever, root: Path) -> Any:
    """The lever's value as the project's checkout `root` holds it; None when not readable.

    Only a value lever in a YAML file of the project's own repo is read; the map's `now` is
    the value of the day the map was written, the file is the truth after a change (T24).
    """
    place = lever.place
    path = root / place.file
    if lever.words or place.in_code or place.repo or path.suffix != ".yaml" or not path.is_file():
        return None
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        value = now_of(lever, {k: get(doc, k) for k in keys(lever)})
    except (LeverError, yaml.YAMLError, OSError):
        return None
    return value if inside(lever.range, value) else None


def live(project: ProjectLevers, root: Path) -> ProjectLevers:
    """The project's levers with `now` read from its checkout where the file has it."""
    fresh = []
    for lever in project.levers:
        value = current(lever, root)
        fresh.append(lever if value is None else replace(lever, now=value))
    return replace(project, levers=tuple(fresh))
