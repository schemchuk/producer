"""Versioned JSON contracts the producer writes or reads, checked by their JSON Schema
and, where a schema cannot say it, by a few checks in code (`_CHECKS`).

A document names its contract and version in `contract` (for example `findings/v1` or
`stats/v1.1`); the schema is `schema/<name>.v<major>.json`, or `schema/<name>.v<major>.<minor>.json`
for a minor above 0, in this repo. A minor only adds optional fields, so the checks in code
are kept per major. Copies of contracts owned by other
repos are listed with their commit in `schema/README.md`.
"""

from __future__ import annotations

import itertools
import json
import re
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from producer import sources
from producer.config import REPO_ROOT

SCHEMA_DIR = REPO_ROOT / "schema"
_CONTRACT = re.compile(
    r"^(?P<name>[a-z][a-z0-9-]*)/v(?P<major>[1-9][0-9]*)(?:\.(?P<minor>[1-9][0-9]*))?$"
)


class ContractError(Exception):
    """A document does not meet its contract, or names one the producer does not know."""


def known(name: str) -> list[int]:
    """Majors of a contract that have a schema here, lowest first."""
    majors = []
    for path in SCHEMA_DIR.glob(f"{name}.v*.json"):
        suffix = path.name.removeprefix(f"{name}.v").removesuffix(".json")
        if suffix.isdigit():
            majors.append(int(suffix))
    return sorted(majors)


def minors(name: str, major: int) -> list[int]:
    """Minors of one major that have a schema here, 0 (the major's own file) first."""
    found = [0] if (SCHEMA_DIR / f"{name}.v{major}.json").is_file() else []
    for path in SCHEMA_DIR.glob(f"{name}.v{major}.*.json"):
        suffix = path.name.removeprefix(f"{name}.v{major}.").removesuffix(".json")
        if suffix.isdigit():
            found.append(int(suffix))
    return sorted(found)


def _schema_file(name: str, major: int, minor: int) -> Path:
    version = f"{major}.{minor}" if minor else str(major)
    return SCHEMA_DIR / f"{name}.v{version}.json"


@cache
def _validator(name: str, major: int, minor: int = 0) -> Draft202012Validator:
    schema = json.loads(_schema_file(name, major, minor).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


# Slack for rounding between a timeline and the published file's length, in seconds.
_DURATION_SLACK_S = 0.05


def _no_checks(doc: dict[str, Any]) -> list[str]:
    return []


def _stats_v1(doc: dict[str, Any]) -> list[str]:
    """What JSON Schema cannot say about stats/v1 and its minors: order and bounds."""
    problems = []
    period = doc["period"]
    if period["start"] > period["end"]:
        problems.append(f"period: start {period['start']} is after end {period['end']}")
    duration = doc["duration_s"]
    for i, segment in enumerate(doc["timeline"]):
        start, end = segment["start_s"], segment["end_s"]
        if end <= start:
            problems.append(f"timeline/{i}: end_s {end} is not after start_s {start}")
        if end > duration + _DURATION_SLACK_S:
            problems.append(f"timeline/{i}: end_s {end} is past duration_s {duration}")
    ratios = [p["elapsedVideoTimeRatio"] for p in doc["retention"].get("points", [])]
    for i, (before, after) in enumerate(itertools.pairwise(ratios)):
        if after <= before:
            problems.append(f"retention/points/{i + 1}: elapsedVideoTimeRatio is not rising")
    return problems


def _sources_in(node: Any) -> list[tuple[str, str]]:
    """Every (where, source id) in a document, where a mapping holds a `source`."""
    found: list[tuple[str, str]] = []

    def walk(value: Any, where: str) -> None:
        if isinstance(value, dict):
            if isinstance(value.get("source"), str):
                found.append((where, value["source"]))
            for key, child in value.items():
                walk(child, f"{where}/{key}" if where else str(key))
        elif isinstance(value, list):
            for i, child in enumerate(value):
                walk(child, f"{where}/{i}" if where else str(i))

    walk(node, "")
    return found


def _card_v1(doc: dict[str, Any]) -> list[str]:
    """Every number of a card names a source on the lawful list (spec F2, criterion 2)."""
    known = sources.whitelist()
    return [
        f"{where}: source {source!r} is not on the lawful list"
        for where, source in _sources_in(doc)
        if source not in known
    ]


_CHECKS: dict[str, Callable[[dict[str, Any]], list[str]]] = {
    "stats/v1": _stats_v1,
    "card/v1": _card_v1,
}


def validate(doc: Any, name: str) -> None:
    """Check `doc` against the contract `name` in the version the document names."""
    if not isinstance(doc, dict):
        raise ContractError(f"{name}: a document must be a JSON object")
    contract = doc.get("contract")
    match = _CONTRACT.match(contract) if isinstance(contract, str) else None
    if match is None or match["name"] != name:
        raise ContractError(
            f"{name}: field 'contract' must be '{name}/v<major>[.<minor>]', got {contract!r}"
        )
    major, minor = int(match["major"]), int(match["minor"] or 0)
    majors = known(name)
    if major not in majors:
        listed = ", ".join(f"v{m}" for m in majors) or "none"
        raise ContractError(f"{name}: unknown major v{major} (known: {listed})")
    if minor not in minors(name, major):
        listed = ", ".join(f"v{major}.{m}" for m in minors(name, major))
        raise ContractError(f"{name}: unknown minor v{major}.{minor} (known: {listed})")
    label = f"{name}/v{major}" + (f".{minor}" if minor else "")
    errors = sorted(_validator(name, major, minor).iter_errors(doc), key=lambda e: list(e.path))
    if errors:
        lines = [f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}" for e in errors]
        raise ContractError(f"{label}: " + "; ".join(lines))
    problems = _CHECKS.get(f"{name}/v{major}", _no_checks)(doc)
    if problems:
        raise ContractError(f"{label}: " + "; ".join(problems))


def load(path: Path, name: str) -> dict[str, Any]:
    """Read a JSON file and check it against the contract `name`."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractError(f"{path}: cannot read JSON: {error}") from error
    try:
        validate(doc, name)
    except ContractError as error:
        raise ContractError(f"{path}: {error}") from error
    result: dict[str, Any] = doc
    return result
