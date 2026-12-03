"""Versioned JSON contracts the producer writes or reads, checked by their JSON Schema.

A document names its contract and major in `contract` (for example `findings/v1`); the
schema is `schema/<name>.v<major>.json` in this repo. Copies of contracts owned by other
repos are listed with their commit in `schema/README.md`.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from producer.config import REPO_ROOT

SCHEMA_DIR = REPO_ROOT / "schema"
_CONTRACT = re.compile(r"^(?P<name>[a-z][a-z0-9-]*)/v(?P<major>[1-9][0-9]*)$")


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


@cache
def _validator(name: str, major: int) -> Draft202012Validator:
    schema = json.loads((SCHEMA_DIR / f"{name}.v{major}.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate(doc: Any, name: str) -> None:
    """Check `doc` against the contract `name` in the major the document names."""
    if not isinstance(doc, dict):
        raise ContractError(f"{name}: a document must be a JSON object")
    contract = doc.get("contract")
    match = _CONTRACT.match(contract) if isinstance(contract, str) else None
    if match is None or match["name"] != name:
        raise ContractError(f"{name}: field 'contract' must be '{name}/v<major>', got {contract!r}")
    major = int(match["major"])
    majors = known(name)
    if major not in majors:
        listed = ", ".join(f"v{m}" for m in majors) or "none"
        raise ContractError(f"{name}: unknown major v{major} (known: {listed})")
    errors = sorted(_validator(name, major).iter_errors(doc), key=lambda e: list(e.path))
    if errors:
        lines = [f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}" for e in errors]
        raise ContractError(f"{name}/v{major}: " + "; ".join(lines))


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
