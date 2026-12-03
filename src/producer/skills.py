"""The vendored skills check (T17, director ADR 007).

Free skills live in `skills/vendor/<name>/` as text only, pinned in `skills/skills.lock.yaml`.
The producer never runs a skill: its text is read into a prompt for `claude -p`, and every
model job here runs with no tools. `check` proves that, the director's way:

- the lock pins a commit and an allowed license, and every vendored file matches its hash;
- no file but text (`*.md`, `LICENSE`) is vendored, so there is no skill code to run;
- each line that asks for the network, a shell, or a write outside the work folder is a
  finding, unless the lock lists it under `reviewed` with the reason it is harmless here;
- no model job in `src/producer/` names tools, so the text cannot make anything happen.
"""

from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from producer.config import REPO_ROOT

SKILLS = REPO_ROOT / "skills"
LOCK = SKILLS / "skills.lock.yaml"
VENDOR = SKILLS / "vendor"
CODE = REPO_ROOT / "src" / "producer"

LICENSES = ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0")
FIELDS = ("source", "version", "commit", "license", "files", "checked", "used_by")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")

PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "network": (
        re.compile(r"https?://"),
        re.compile(r"\b(curl|wget|yt-dlp|youtube-dl|ssh|scp|rsync|git clone)\b"),
        re.compile(r"\b(urllib|requests|httpx|aiohttp|socket|http\.client)\b"),
        re.compile(r"\bfetch\("),
        re.compile(r"\b(pip|pipx|npm|npx|uvx|brew|apt|apt-get)\s+install\b"),
    ),
    "shell": (
        re.compile(r"^allowed-tools:"),
        re.compile(r"\b(subprocess|os\.system|os\.popen|eval|exec)\b"),
        re.compile(r"\b(sudo|bash -c|sh -c|chmod|rm -\w+)\b"),
        re.compile(r"\|\s*(ba)?sh\b"),
        re.compile(r"\bpython3?\s"),
    ),
    "writes": (
        re.compile(r"(~/|\$HOME|/etc/|/usr/|\.\./)"),
        re.compile(r"(?<=\S)\s+>>?\s+\S"),
        re.compile(r"open\([^)]*['\"][wax]"),
        re.compile(r"\b(write_text|write_bytes|json\.dump)\("),
    ),
}


class SkillsError(Exception):
    """The lock file cannot be read."""


@dataclass(frozen=True)
class Issue:
    skill: str
    file: str
    line: int
    kind: str
    text: str

    def __str__(self) -> str:
        where = f"{self.file}:{self.line}" if self.line else self.file
        return f"{self.skill}: {self.kind} at {where}: {self.text}"


def load_lock(path: Path = LOCK) -> dict[str, dict[str, Any]]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise SkillsError(f"{path}: {error}") from error
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise SkillsError(f"{path}: expected a mapping of skill name to entry")
    return data


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_text(path: Path) -> bool:
    return path.name == "LICENSE" or path.suffix == ".md"


def scan_text(text: str) -> list[tuple[int, str, str]]:
    """(line number, kind, line) for each line that asks for the network, a shell or a write."""
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        for kind, patterns in PATTERNS.items():
            if any(p.search(line) for p in patterns):
                hits.append((number, kind, line.strip()))
    return hits


def _entry_issues(name: str, entry: dict[str, Any]) -> list[Issue]:
    issues = []
    missing = [f for f in FIELDS if f not in entry]
    if missing:
        issues.append(Issue(name, "skills.lock.yaml", 0, "lock", f"missing {', '.join(missing)}"))
    if not _COMMIT.match(str(entry.get("commit", ""))):
        issues.append(Issue(name, "skills.lock.yaml", 0, "lock", "commit is not a full sha"))
    if entry.get("license") not in LICENSES:
        issues.append(
            Issue(name, "skills.lock.yaml", 0, "license", f"{entry.get('license')!r} not allowed")
        )
    if not isinstance(entry.get("files"), dict) or "LICENSE" not in entry["files"]:
        issues.append(Issue(name, "skills.lock.yaml", 0, "lock", "files must list LICENSE"))
    return issues


def _skill_issues(name: str, entry: dict[str, Any], folder: Path) -> list[Issue]:
    issues = _entry_issues(name, entry)
    files: dict[str, str] = entry.get("files") or {}
    reviewed = [r for r in entry.get("reviewed") or [] if isinstance(r, dict)]
    used = [False] * len(reviewed)
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        rel = path.relative_to(folder).as_posix()
        if rel not in files:
            issues.append(Issue(name, rel, 0, "lock", "file not in the lock"))
        elif _sha256(path) != files[rel]:
            issues.append(Issue(name, rel, 0, "hash", "does not match the lock"))
        if not _is_text(path) or path.stat().st_mode & 0o111:
            issues.append(Issue(name, rel, 0, "code", "only text is vendored, no skill code"))
            continue
        for number, kind, line in scan_text(path.read_text(encoding="utf-8", errors="replace")):
            match = next(
                (
                    i
                    for i, r in enumerate(reviewed)
                    if r.get("kind") == kind
                    and r.get("file", "SKILL.md") == rel
                    and str(r.get("line", "\0")) in line
                    and r.get("why")
                ),
                None,
            )
            if match is None:
                issues.append(Issue(name, rel, number, kind, line))
            else:
                used[match] = True
    for rel in files:
        if not (folder / rel).is_file():
            issues.append(Issue(name, rel, 0, "lock", "listed in the lock but missing"))
    for r, seen in zip(reviewed, used, strict=True):
        if not seen:
            issues.append(Issue(name, "skills.lock.yaml", 0, "lock", f"stale review: {r}"))
    return issues


def job_issues(code: Path = CODE) -> list[Issue]:
    """A model job that names tools could act on a skill's text: each one is an issue."""
    issues = []
    for path in sorted(code.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            called = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if called == "Job" and any(k.arg == "tools" for k in node.keywords):
                rel = path.relative_to(code.parent.parent).as_posix()
                issues.append(Issue("-", rel, node.lineno, "tools", "a model job names tools"))
    return issues


def check(lock: Path = LOCK, vendor: Path = VENDOR, code: Path = CODE) -> list[Issue]:
    """Every problem with the vendored skills; an empty list means all pass."""
    entries = load_lock(lock)
    issues = []
    folders = {p.name for p in vendor.iterdir() if p.is_dir()} if vendor.is_dir() else set()
    for name in sorted(folders - entries.keys()):
        issues.append(Issue(name, f"vendor/{name}", 0, "lock", "folder not in the lock"))
    for name, entry in sorted(entries.items()):
        folder = vendor / name
        if not folder.is_dir():
            issues.append(Issue(name, f"vendor/{name}", 0, "lock", "in the lock, no folder"))
            continue
        issues += _skill_issues(name, entry, folder)
    return issues + job_issues(code)
