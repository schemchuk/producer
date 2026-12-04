"""Learn from the changes made in his projects (T26, ADR 010, ADR 013, criterion 9).

The fourth source of `producer learn`. Each growth change `producer his apply` made (a done
`his-NNNN` action with a plan item) is judged once, when its window is over: the window of
the plan rules (`knowledge/his/plan.yaml`: days, or videos published since the change,
whichever comes first). The number judged is the one the rule fired on, read before (the
plan item's numbers) and after (the videos inside the window, measured the plan's way).

- helped (better by more than the margin): the change stays, and for a value lever the
  lever map's `now` (`knowledge/his/levers.yaml`) becomes the new value, as a lesson: one
  text change, kept only when every test passes (ADR 010).
- hurt (worse by more than the margin): the change is undone by `producer.his.undo` (a
  revert PR in the project) and logged.
- no clear change, or too few videos in the window: the change stays and is logged.

A window not yet over is not judged. Every verdict is kept in `records/his/judged.json` of
the data clone, and a change is judged once. An ordered title and description (T25, field
`edit`) is not a lever and is not judged here.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from producer import numbers, plan
from producer.config import Config
from producer.grow import DONE, Action, Log
from producer.his import PREFIX, ApplyError
from producer.learn import Lesson
from producer.levers import LeverError, LeverMap

JUDGED = Path("records") / "his" / "judged.json"
MAP = "his/levers.yaml"  # under knowledge/

Verdict = Literal["helped", "hurt", "flat", "unclear"]
Undo = Callable[[str], Action]  # action id -> the undone action; raises ApplyError


@dataclass(frozen=True)
class Settings:
    min_videos: int  # videos inside the window needed to judge
    margin: float  # share of the number before; a smaller move is "flat"


def settings(learn_settings: dict[str, Any]) -> Settings:
    raw = learn_settings.get("his") or {}
    result = Settings(int(raw.get("min_videos", 3)), float(raw.get("margin", 0.05)))
    if result.min_videos < 1 or not 0 <= result.margin < 1:
        raise ValueError("learn.yaml his: needs min_videos >= 1 and 0 <= margin < 1")
    return result


@dataclass
class Judged:
    action: str
    project: str
    lever: str
    plan: str
    rule: str | None
    metric: str | None
    before: float | None
    after: float | None
    videos: int  # inside the window
    verdict: Verdict
    date: str
    new: str | None = None  # the value the change set (JSON), for the lesson
    undo_pr: str | None = None
    problem: str | None = None  # an undo that did not go through


# --- the log of verdicts -----------------------------------------------------------------


def read_judged(cfg: Config) -> list[dict[str, Any]]:
    path = cfg.data / JUDGED
    if not path.exists():
        return []
    items: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["judged"]
    return items


def write_judged(cfg: Config, items: list[dict[str, Any]]) -> None:
    path = cfg.data / JUDGED
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"judged": items}, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


# --- judging -----------------------------------------------------------------------------


def _when(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def window(
    start: datetime, videos: list[plan.Numbers], now: datetime, rules: plan.Rules
) -> tuple[list[plan.Numbers], bool]:
    """The videos inside the change's window (oldest first), and whether the window is over."""
    end = start + timedelta(days=rules.window_days)
    after = sorted((v for v in videos if start < v.published_at < end),
                   key=lambda v: v.published_at)[: rules.window_videos]  # fmt: skip
    return after, now >= end or len(after) >= rules.window_videos


def verdict(before: float | None, after: float | None, margin: float) -> Verdict:
    """Every rule's number is "more is better" (the rules fire below a bar)."""
    if before is None or after is None:
        return "unclear"
    bar = margin * abs(before)
    if after - before > bar:
        return "helped"
    if before - after > bar:
        return "hurt"
    return "flat"


def _plan_item(cfg: Config, plan_id: str) -> dict[str, Any] | None:
    path = cfg.data / plan.FOLDER / f"{plan_id[:10]}.json"
    if not path.is_file():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    return next((i for i in doc.get("items", []) if i.get("id") == plan_id), None)


def ripe(
    cfg: Config, rules: plan.Rules, s: Settings, now: datetime
) -> tuple[list[Judged], list[str]]:
    """Verdicts for the changes whose window is over and that were not judged yet.

    Also the notes (Ukrainian) on changes still inside their window. Nothing is written.
    """
    seen = {j["action"] for j in read_judged(cfg)}
    by_id = {r.id: r for r in rules.rules}
    found, notes = [], []
    cache: dict[str, list[plan.Numbers]] = {}
    for a in Log(cfg.data).all():
        if not a.id.startswith(PREFIX) or a.field == "edit" or a.plan is None:
            continue
        if a.status != DONE or a.id in seen:
            continue
        entry = _plan_item(cfg, a.plan) or {}
        rule = by_id.get(str(entry.get("rule")))
        if a.channel not in cache:
            cache[a.channel] = plan.read(cfg, a.channel)
        inside, over = window(_when(a.at), cache[a.channel], now, rules)
        if not over:
            notes.append(
                f"{plan.NAMES.get(a.channel, a.channel)}: {a.field} у вікні "
                f"({len(inside)} з {rules.window_videos} відео)"
            )
            continue
        metric = rule.metric if rule else None
        before = (entry.get("numbers") or {}).get(metric) if metric else None
        after = plan.measure(inside).get(metric) if metric else None
        judged: Verdict = (
            "unclear" if len(inside) < s.min_videos else verdict(before, after, s.margin)
        )
        found.append(Judged(
            a.id, a.channel, a.field, a.plan, rule.id if rule else entry.get("rule"), metric,
            before, after, len(inside), judged, now.date().isoformat(), new=a.new,
        ))  # fmt: skip
    if not found and not notes and not seen:
        notes.append("його проєкти: ще жодної застосованої зміни важеля")
    return found, notes


# --- the lesson: the lever map's `now` --------------------------------------------------


def _now_text(value: Any) -> str:
    if isinstance(value, dict) and set(value) == {"min", "max"}:
        return f"{{min: {json.dumps(value['min'])}, max: {json.dumps(value['max'])}}}"
    return json.dumps(value, ensure_ascii=False)


def lesson(j: Judged, lever_map: LeverMap, knowledge: Path) -> Lesson | None:
    """A helped value lever: its `now` in the lever map becomes the value the change set.

    None for a words lever (the brief stays in the project's file, nothing to learn here), a
    lever whose `now` already holds the value, or a block that cannot be found exactly.
    """
    if j.verdict != "helped" or j.new is None:
        return None
    try:
        lever = lever_map.project(j.project).lever(j.lever)
    except LeverError:
        return None
    new = json.loads(j.new)
    if lever.words or lever.now == new:
        return None
    lines = (knowledge / MAP).read_text(encoding="utf-8").splitlines(keepends=True)
    try:
        top = lines.index(f"  {j.project}:\n")
        first = next(i for i in range(top + 1, len(lines))
                     if lines[i].strip() == f"- id: {j.lever}")  # fmt: skip
    except (ValueError, StopIteration):
        return None
    last = first + 1
    while last < len(lines) and not lines[last].lstrip().startswith("- id:") and (
            lines[last].startswith("        ") or not lines[last].strip()):  # fmt: skip
        last += 1
    block = lines[first:last]
    pad = " " * 8
    row = f"{pad}now: {_now_text(new)}\n"
    at = [i for i, line in enumerate(block) if line.startswith(f"{pad}now:")]
    if at:
        changed = block[: at[0]] + [row] + block[at[0] + 1 :]
    else:
        words = [i for i, line in enumerate(block) if line.startswith(f"{pad}words:")]
        if not words:
            return None
        changed = block[: words[0]] + [row] + block[words[0] :]
    return Lesson(
        file=MAP,
        old="".join(block),
        new="".join(changed),
        title=f"{j.project} {j.lever} now {_now_text(new)}"[:60],
        why=(
            f"{j.action} ({j.plan}) helped: {j.metric} {j.before} -> {j.after} "
            f"over {j.videos} videos"
        ),  # fmt: skip
        source="his",
    )


# --- the run ------------------------------------------------------------------------------


@dataclass
class Result:
    lessons: list[Lesson]
    judged: list[Judged]
    notes: list[str]


def run(
    cfg: Config,
    lever_map: LeverMap,
    rules: plan.Rules,
    s: Settings,
    knowledge: Path,
    undo: Undo | None,
    now: datetime,
) -> Result:
    """Judge every ripe change; undo the ones that hurt (`undo` None: a dry run, no writes)."""
    names = [p.name for p in cfg.projects if p.kind == "his" and p.stats is not None]
    if names:
        numbers.refresh(cfg, names)
    found, notes = ripe(cfg, rules, s, now)
    for j in found:
        if j.verdict != "hurt" or undo is None:
            continue
        try:
            j.undo_pr = undo(j.action).revert_pr
        except ApplyError as error:
            j.problem = str(error)[:300]
    if undo is not None:
        final = [j for j in found if j.problem is None]  # a failed undo is tried next week
        if final:
            write_judged(cfg, read_judged(cfg) + [asdict(j) for j in final])
    lessons = [x for j in found if (x := lesson(j, lever_map, knowledge)) is not None]
    return Result(lessons, found, notes)


WORDS = {"helped": "допомогла", "hurt": "зашкодила", "flat": "без помітної різниці",
         "unclear": "неясно (замало даних)"}  # fmt: skip


def lines(result: Result) -> list[str]:
    """The judged changes as lines of the weekly learning summary, in Ukrainian."""
    out = []
    for j in result.judged:
        name = plan.NAMES.get(j.project, j.project)
        text = (f"{name}: зміна {j.action} ({j.lever}) {WORDS[j.verdict]}: "
                f"{j.metric} {j.before} → {j.after}, {j.videos} відео")  # fmt: skip
        if j.undo_pr:
            text += f"; відкотив ({j.undo_pr})"
        if j.problem:
            text += f"; відкат не вдався, спробую знову: {j.problem}"
        out.append(text)
    return out
