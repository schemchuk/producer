"""The lawful source list (T09, spec F1, F2, F8, ADR 009).

`knowledge/sources.yaml` names every place the producer may take data from. A network call
goes out only to a URL under an `api` entry's prefixes (`check_url`, called by each
transport before it sends); a card names a source id that must be on the list (`require`).
Anything else is refused with `SourceError`, before any request is made.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlsplit

import yaml

from producer.config import REPO_ROOT

WHITELIST = REPO_ROOT / "knowledge" / "sources.yaml"
KINDS = ("api", "files")
LOOPBACK = ("127.0.0.1", "localhost")  # plain http is allowed only to this machine
_ID = re.compile(r"^[a-z][a-z0-9-]*$")

Kind = Literal["api", "files"]


class SourceError(Exception):
    """A source is not on the lawful list, or the list itself is wrong."""


@dataclass(frozen=True)
class Source:
    id: str
    kind: Kind
    what: str
    basis: str
    terms: str
    urls: tuple[str, ...]

    def covers(self, url: str) -> bool:
        """True when `url` is under one of this source's prefixes (same scheme and host)."""
        parts = urlsplit(url)
        for prefix in self.urls:
            allowed = urlsplit(prefix)
            if (
                parts.scheme == allowed.scheme
                and parts.netloc == allowed.netloc
                and parts.path.startswith(allowed.path)
            ):
                return True
        return False


def _entry(raw: Any, path: Path) -> Source:
    if not isinstance(raw, dict):
        raise SourceError(f"{path}: each source must be a mapping")
    entry = cast(dict[str, Any], raw)
    sid = entry.get("id")
    if not isinstance(sid, str) or not _ID.match(sid):
        raise SourceError(f"{path}: bad source id {sid!r}")
    for field in ("what", "basis", "terms"):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            raise SourceError(f"{path}: source {sid!r} has no {field!r}")
    if not entry["terms"].startswith("https://"):
        raise SourceError(f"{path}: source {sid!r}: terms must be an https link")
    kind = entry.get("kind")
    if kind not in KINDS:
        raise SourceError(f"{path}: source {sid!r}: kind must be one of {KINDS}, got {kind!r}")
    urls = entry.get("urls", [])
    if not isinstance(urls, list) or not all(isinstance(u, str) for u in urls):
        raise SourceError(f"{path}: source {sid!r}: urls must be a list of strings")
    if kind == "api":
        if not urls:
            raise SourceError(f"{path}: api source {sid!r} has no urls")
        for url in urls:
            parts = urlsplit(url)
            local = parts.scheme == "http" and parts.hostname in LOOPBACK
            if (
                (parts.scheme != "https" and not local)
                or not parts.netloc
                or not parts.path.endswith("/")
            ):
                raise SourceError(
                    f"{path}: source {sid!r}: url {url!r} must be https"
                    " (http only to this machine) and end with '/'"
                )
    elif urls:
        raise SourceError(f"{path}: files source {sid!r} must not have urls")
    return Source(
        id=sid,
        kind=cast(Kind, kind),
        what=entry["what"],
        basis=entry["basis"],
        terms=entry["terms"],
        urls=tuple(urls),
    )


@cache
def whitelist(path: Path = WHITELIST) -> dict[str, Source]:
    """The lawful sources by id, checked: unique ids, a basis and terms for each."""
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise SourceError(f"{path}: cannot read: {error}") from error
    if not isinstance(doc, dict) or not isinstance(doc.get("sources"), list):
        raise SourceError(f"{path}: needs a list 'sources'")
    found: dict[str, Source] = {}
    for raw in doc["sources"]:
        source = _entry(raw, path)
        if source.id in found:
            raise SourceError(f"{path}: source {source.id!r} is listed twice")
        found[source.id] = source
    return found


def require(source_id: str, path: Path = WHITELIST) -> Source:
    """The source named `source_id`; refused when it is not on the list."""
    try:
        return whitelist(path)[source_id]
    except KeyError:
        raise SourceError(f"source {source_id!r} is not on the lawful list ({path})") from None


def check_url(url: str, path: Path = WHITELIST) -> Source:
    """The `api` source that covers `url`; refused (nothing sent) when none does."""
    for source in whitelist(path).values():
        if source.kind == "api" and source.covers(url):
            return source
    host = urlsplit(url).netloc or url
    raise SourceError(f"{host}: not on the lawful source list ({path}); request not sent")
