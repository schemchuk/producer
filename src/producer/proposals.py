"""The seven parts of a channel proposal (T09, spec F4, ADR 009).

`knowledge/proposals/parts.yaml` names the parts, their headings and the Ukrainian labels he
reads in Telegram; `template.md` is the one-page form. `missing` says which parts a written
page lacks: a page with any part missing, or a part left empty, is not sent (criterion 4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from producer.config import REPO_ROOT

PROPOSALS = REPO_ROOT / "knowledge" / "proposals"
PARTS = PROPOSALS / "parts.yaml"
TEMPLATE = PROPOSALS / "template.md"
_HEADING = re.compile(r"^##[ \t]+(?P<title>.+?)[ \t]*#*[ \t]*$", re.MULTILINE)


class PartsError(Exception):
    """The parts file is wrong."""


@dataclass(frozen=True)
class Part:
    id: str
    heading: str
    label: str


def load_parts(path: Path = PARTS) -> tuple[Part, ...]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw = doc.get("parts") if isinstance(doc, dict) else None
    if not isinstance(raw, list) or not raw:
        raise PartsError(f"{path}: needs a list 'parts'")
    parts = []
    for item in raw:
        if not isinstance(item, dict) or not all(
            isinstance(item.get(k), str) and item[k] for k in ("id", "heading", "label")
        ):
            raise PartsError(f"{path}: each part needs an 'id', a 'heading' and a 'label'")
        parts.append(Part(id=item["id"], heading=item["heading"], label=item["label"]))
    if len({p.id for p in parts}) != len(parts):
        raise PartsError(f"{path}: part ids must be unique")
    return tuple(parts)


def sections(page: str) -> dict[str, str]:
    """The page's `## ` sections by heading (case and spacing ignored), each with its text."""
    found: dict[str, str] = {}
    matches = list(_HEADING.finditer(page))
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(page)
        found[_key(match["title"])] = page[match.end() : end].strip()
    return found


def _key(heading: str) -> str:
    return " ".join(heading.split()).casefold()


def missing(page: str, parts: tuple[Part, ...] | None = None) -> list[str]:
    """Ids of the parts the page lacks or leaves empty, in the parts' order.

    A part is found under its heading or under its Ukrainian label.
    """
    parts = parts or load_parts()
    have = sections(page)
    return [p.id for p in parts if not (have.get(_key(p.heading)) or have.get(_key(p.label)))]
