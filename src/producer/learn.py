"""The weekly self-learning loop (T16, spec F12, ADR 010, criterion 9).

Sources -> lessons. A lesson is one exact text change to one file of `knowledge/` that
`knowledge/learn.yaml` lets a lesson touch. Each lesson is applied alone, the full test
suite runs, and it is kept (one commit in this repo, pushed) or dropped (the file put back).
Both are logged in `records/lessons.json` of the data clone; `undo` reverts a kept one with
`git revert`, after the tests pass on the reverted tree. A lesson once tried is never
offered again, so an undone lesson stays undone.

Sources today: the market scan's yield per query (`records/scan-log.json`) and the growth
changes made in his projects, judged before / after their window (T26, `producer.his_learn`,
passed in as `more`). Own channel numbers, his answers and confirmed findings join as their
data appears; until then the summary says what each one is waiting for.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import yaml

from producer import config, learning, scan

SETTINGS = config.REPO_ROOT / "knowledge" / "learn.yaml"
LOG = Path("records") / "lessons.json"
TEST_COMMAND = [sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"]

Check = Callable[[Path], tuple[bool, str]]


class LearnError(Exception):
    """A lesson or the loop cannot go on; nothing half-done is left behind."""


@dataclass(frozen=True)
class Lesson:
    file: str  # path under knowledge/
    old: str  # exact text, found exactly once
    new: str
    title: str  # one line, English, for the commit and the log
    why: str
    source: str  # market | his | own-numbers | advice | answers | findings

    def key(self) -> tuple[str, str, str]:
        return (self.file, self.old, self.new)


@dataclass
class Summary:
    kept: list[dict[str, Any]] = field(default_factory=list)
    dropped: list[dict[str, Any]] = field(default_factory=list)
    waiting: list[str] = field(default_factory=list)
    problem: str | None = None
    his: list[str] = field(default_factory=list)  # judged changes in his projects (T26)
    market: list[str] = field(default_factory=list)  # what grows from zero (T33)


def tests(repo: Path) -> tuple[bool, str]:
    """The full test suite of `repo`; passed, and the tail of its output."""
    done = subprocess.run(
        TEST_COMMAND, cwd=repo, capture_output=True, text=True, check=False, timeout=30 * 60
    )
    return done.returncode == 0, (done.stdout + done.stderr).strip()[-1500:]


def load_settings(path: Path = SETTINGS) -> dict[str, Any]:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise LearnError(f"{path}: cannot read: {error}") from error
    if not isinstance(doc, dict) or not isinstance(doc.get("may_change"), list):
        raise LearnError(f"{path}: needs a 'may_change' list")
    return doc


def allowed(file: str, settings: dict[str, Any]) -> bool:
    parts = Path(file).parts
    if Path(file).is_absolute() or ".." in parts:
        return False
    return any(fnmatch(file, pattern) for pattern in settings["may_change"])


# the log in the data clone


def read_log(cfg: config.Config) -> list[dict[str, Any]]:
    path = cfg.data / LOG
    if not path.exists():
        return []
    items: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["lessons"]
    return items


def write_log(cfg: config.Config, items: list[dict[str, Any]]) -> None:
    path = cfg.data / LOG
    path.parent.mkdir(exist_ok=True)
    text = json.dumps({"lessons": items}, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


# sources


def market_lessons(
    cfg: config.Config, settings: dict[str, Any], repo: Path
) -> tuple[list[Lesson], str | None]:
    """Drop queries that ran `min_runs` times and never brought a channel the rule kept."""
    rules = settings.get("queries", {})
    min_runs, min_queries = int(rules.get("min_runs", 4)), int(rules.get("min_queries", 21))
    runs: dict[str, int] = {}
    kept: dict[str, int] = {}
    for day in scan.read_yields(cfg):
        for item in day["queries"]:
            runs[item["q"]] = runs.get(item["q"], 0) + 1
            kept[item["q"]] = kept.get(item["q"], 0) + item["kept"]
    path = repo / "knowledge" / "market" / "queries.yaml"
    queries = scan.load_queries(path)
    ready = [q for q in queries if runs.get(q.q, 0) >= min_runs]
    if not ready:
        most = max(runs.values(), default=0)
        return [], f"ринок: найдовший запит пройшов {most} раз(и) з {min_runs} потрібних"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    room = len(queries) - min_queries
    lessons = []
    for q in ready:
        if kept.get(q.q, 0) or room <= 0:
            continue
        line = [x for x in lines if f'q: "{q.q}"' in x]
        if len(line) != 1:
            continue
        lessons.append(
            Lesson(
                file="market/queries.yaml",
                old=line[0],
                new="",
                title=f"drop query {q.q!r}"[:60],
                why=f"{runs[q.q]} scans, no channel kept by the rule",
                source="market",
            )
        )
        room -= 1
    return lessons, None


def waiting(cfg: config.Config) -> list[str]:
    """What each source without lessons yet is waiting for (Ukrainian, for the summary)."""
    notes = []
    channels = cfg.data / "records" / "settings"
    if not channels.is_dir() or not any(channels.glob("*.yaml")):
        notes.append("свої канали: ще нема каналу з цифрами")
    actions = cfg.data / "records" / "actions.json"
    done = json.loads(actions.read_text("utf-8"))["actions"] if actions.exists() else []
    if not done:
        notes.append("минулі поради: ще нема жодної дії на каналі")
    answers = cfg.data / "records" / "proposals.json"
    asked = json.loads(answers.read_text("utf-8"))["proposals"] if answers.exists() else []
    if not asked:
        notes.append("твої відповіді: ще нема жодної пропозиції")
    notes.append("знахідки: перевірка, чи вони справдились, чекає двох раундів знахідок")
    return notes


# applying


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def _next_id(items: list[dict[str, Any]]) -> str:
    return f"lesson-{len(items) + 1:04d}"


def apply(
    lesson: Lesson,
    lesson_id: str,
    repo: Path,
    settings: dict[str, Any],
    check: Check,
    now: datetime,
) -> dict[str, Any]:
    """Apply one lesson, run the tests, commit it or put the file back; the log entry."""
    entry: dict[str, Any] = {"id": lesson_id, "date": now.date().isoformat(), **asdict(lesson)}
    if not allowed(lesson.file, settings):
        return {**entry, "status": "refused", "reason": "a lesson may not change this file"}
    path = repo / "knowledge" / lesson.file
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if text.count(lesson.old) != 1:
        return {**entry, "status": "refused", "reason": "the old text is not there exactly once"}
    path.write_text(text.replace(lesson.old, lesson.new), encoding="utf-8")
    passed, output = check(repo)
    if not passed:
        path.write_text(text, encoding="utf-8")
        return {**entry, "status": "dropped", "reason": "tests failed", "tests": output}
    message = f"chore(knowledge): {lesson_id} {lesson.title}"[:72]
    _git(repo, "add", "--", str(path))
    done = _git(repo, "commit", "-q", "-m", f"{message}\n\n{lesson.why}\n\nLesson: {lesson_id}")
    if done.returncode != 0:
        _git(repo, "reset", "-q", "HEAD", "--", str(path))
        path.write_text(text, encoding="utf-8")
        return {**entry, "status": "dropped", "reason": f"commit: {done.stderr.strip()[:200]}"}
    commit = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return {**entry, "status": "kept", "commit": commit}


def _ready(repo: Path) -> str | None:
    if _git(repo, "status", "--porcelain").stdout.strip():
        return f"у {repo} є незбережені зміни, уроків не застосовую"
    pulled = _git(repo, "pull", "--rebase", "-q")
    if pulled.returncode != 0:
        return f"git pull: {pulled.stderr.strip()[:200]}"
    return None


def run(
    cfg: config.Config,
    repo: Path = config.REPO_ROOT,
    check: Check = tests,
    now: datetime | None = None,
    lessons: list[Lesson] | None = None,
    push: bool = True,
    more: list[Lesson] | None = None,
) -> Summary:
    """One weekly run: every new lesson applied alone, kept or dropped, all logged.

    `more`: lessons from other sources (his projects' changes, T26), tried after the market's.
    """
    now = now or datetime.now(UTC)
    summary = Summary()
    settings = load_settings(repo / "knowledge" / "learn.yaml")
    if push and (problem := _ready(repo)):
        summary.problem = problem
        return summary
    if lessons is None:
        lessons, note = market_lessons(cfg, settings, repo)
        summary.waiting = ([note] if note else []) + waiting(cfg)
    lessons = list(lessons) + list(more or [])
    log = read_log(cfg)
    tried = {(e["file"], e["old"], e["new"]) for e in log}
    for lesson in lessons:
        if lesson.key() in tried:
            continue
        entry = apply(lesson, _next_id(log), repo, settings, check, now)
        log.append(entry)
        tried.add(lesson.key())
        (summary.kept if entry["status"] == "kept" else summary.dropped).append(entry)
    write_log(cfg, log)
    if summary.kept and push:
        pushed = _git(repo, "push", "-q")
        if pushed.returncode != 0:
            summary.problem = f"git push: {pushed.stderr.strip()[:200]}"
    return summary


def undo(
    cfg: config.Config,
    lesson_id: str,
    repo: Path = config.REPO_ROOT,
    check: Check = tests,
    now: datetime | None = None,
    push: bool = True,
) -> dict[str, Any]:
    """Revert a kept lesson by `git revert`, kept only if the tests pass; the log entry."""
    now = now or datetime.now(UTC)
    log = read_log(cfg)
    entry = next((e for e in log if e["id"] == lesson_id), None)
    if entry is None or entry["status"] != "kept":
        raise LearnError(f"{lesson_id}: no kept lesson with this id")
    if push and (problem := _ready(repo)):
        raise LearnError(problem)
    if _git(repo, "revert", "--no-commit", entry["commit"]).returncode != 0:
        _git(repo, "revert", "--abort")
        raise LearnError(f"{lesson_id}: git revert does not apply cleanly")
    passed, output = check(repo)
    if not passed:
        _git(repo, "revert", "--abort")
        raise LearnError(f"{lesson_id}: tests fail without it, kept:\n{output}")
    done = _git(repo, "commit", "-q", "-m", f"revert: {lesson_id}\n\nUndo-lesson: {lesson_id}")
    if done.returncode != 0:
        _git(repo, "revert", "--abort")
        raise LearnError(f"{lesson_id}: commit: {done.stderr.strip()[:200]}")
    if push and _git(repo, "push", "-q").returncode != 0:
        raise LearnError(f"{lesson_id}: reverted here, but git push failed")
    entry.update(status="undone", undone=now.date().isoformat())
    write_log(cfg, log)
    return entry


def message(summary: Summary, period: learning.Period, now: datetime) -> tuple[str, learning.Kind]:
    """The weekly summary for Telegram: "working" in the learning month, else a report."""
    if summary.problem:
        return f"Навчання цього тижня не відбулося: {summary.problem}", "request"
    head = f"Навчання: уроків збережено {len(summary.kept)}, відкинуто {len(summary.dropped)}."
    if summary.his:
        head += f" Змін у його проєктах оцінено: {len(summary.his)}."
    why = [f"• {note}" for note in summary.waiting]
    if not summary.kept and not summary.dropped and why:
        head += " Урок береться лише з доказу; кожному джерелу його ще бракує:"
    if period.active(now.date()):
        his = [f"• {line}" for line in summary.his]
        return learning.working(period, now.date(), [head, *his, *why, *summary.market]), "working"
    lines = [head]
    lines += [f"• {e['id']}: {e['title']} (скасувати: producer undo-lesson {e['id']})"
              for e in summary.kept]  # fmt: skip
    lines += [f"• {e['id']} відкинуто: {e['reason']}" for e in summary.dropped]
    lines += [f"• {line}" for line in summary.his]
    lines += why
    lines += summary.market
    return "\n".join(lines), "report"


def worth_sending(summary: Summary, market_moved: bool, now: datetime) -> bool:
    """Learning runs daily (T34); he hears of it on Mondays and on days something changed."""
    changed = summary.kept or summary.dropped or summary.his or summary.problem
    return bool(changed) or market_moved or now.weekday() == 0
