"""The weekly growth plan of his projects (T21, ADR 009, ADR 013): `producer his plan`.

Per project, code measures the newest videos of its `stats/v1` export (T05, v1.1 numbers
from T20) and walks the rules of `knowledge/his/plan.yaml` in order: the first rule that
fires, on a lever the project has, with a change that fits the lever, is the week's pick.
At most one lever per project; a lever stays put for its window (days or videos, whichever
comes first) and no other lever of that project is picked meanwhile. The model writes only
the reason (`claude -p`, job `his-plan`), from numbers only.

A lever with `words: true` changes only by a brief from the rules file (shape, never his
words, spec F9, AC14); a lever without words only by a value inside its range. Any other
change is refused before it is written. The plan is kept in `records/his/<date>.json` of
the data clone; T24 applies it.
"""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any, Literal

import yaml
from brain.claude import Job

from producer import numbers
from producer.config import REPO_ROOT, Config
from producer.findings import Asker
from producer.levers import Lever, LeverMap, ProjectLevers, inside, live

RULES_FILE = REPO_ROOT / "knowledge" / "his" / "plan.yaml"
JOB = Job("his-plan", timeout=5 * 60)
FOLDER = Path("records") / "his"
METRICS = ("avp_median", "start_hold_median", "likes_per_100", "comments_per_100", "feed_share")
START_AT = 0.1  # the point of the curve `start_hold_median` reads
NAMES = {"hivewood": "Hivewood", "beekeeper": "Фабрика пасічника"}

Status = Literal["change", "hold", "keep", "not-enough-data"]


class PlanError(Exception):
    """The rules are wrong, or a change broke them."""


@dataclass(frozen=True)
class Rule:
    id: str
    metric: str
    below: float
    lever: str
    brief: str | None = None
    step: float | dict[str, float] | None = None


@dataclass(frozen=True)
class Rules:
    min_videos: int
    recent: int
    window_days: int
    window_videos: int
    max_reason_chars: int
    rules: tuple[Rule, ...]
    briefs: dict[str, str]


def _rule(raw: Any, briefs: dict[str, str]) -> Rule:
    if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
        raise PlanError("a rule needs an id")
    where = f"rule {raw['id']}"
    when = raw.get("when")
    if not isinstance(when, dict) or when.get("metric") not in METRICS:
        raise PlanError(f"{where}: when.metric must be one of {', '.join(METRICS)}")
    below = when.get("below")
    if not isinstance(below, int | float) or isinstance(below, bool):
        raise PlanError(f"{where}: when.below must be a number")
    if not isinstance(raw.get("lever"), str):
        raise PlanError(f"{where}: lever is missing")
    brief, step = raw.get("brief"), raw.get("step")
    if (brief is None) == (step is None):
        raise PlanError(f"{where}: needs exactly one of brief or step")
    if brief is not None and brief not in briefs:
        raise PlanError(f"{where}: brief {brief!r} is not in briefs")
    if step is not None:
        pair = isinstance(step, dict) and set(step) == {"min", "max"}
        if not (pair or (isinstance(step, int | float) and not isinstance(step, bool))):
            raise PlanError(f"{where}: step must be a number or {{min, max}}")
    return Rule(raw["id"], when["metric"], float(below), raw["lever"], brief, step)


def parse_rules(doc: Any) -> Rules:
    try:
        briefs = doc["briefs"]
        if not isinstance(briefs, dict) or not all(
            isinstance(v, str) and v.strip() for v in briefs.values()
        ):
            raise PlanError("briefs must map ids to text")
        rules = Rules(
            int(doc["min_videos"]),
            int(doc["recent"]),
            int(doc["window"]["days"]),
            int(doc["window"]["videos"]),
            int(doc["max_reason_chars"]),
            tuple(_rule(r, briefs) for r in doc["rules"]),
            {str(k): str(v).strip() for k, v in briefs.items()},
        )
    except (KeyError, TypeError, ValueError) as error:
        raise PlanError(f"plan rules: {error}") from error
    ids = [r.id for r in rules.rules]
    if len(set(ids)) != len(ids):
        raise PlanError("plan rules: a rule id is used twice")
    if not 1 <= rules.min_videos <= rules.recent or rules.window_days < 1:
        raise PlanError("plan rules: needs 1 <= min_videos <= recent and window days >= 1")
    if rules.window_videos < 1 or rules.max_reason_chars < 100:
        raise PlanError("plan rules: needs window videos >= 1 and max_reason_chars >= 100")
    return rules


@cache
def load_rules(path: Path = RULES_FILE) -> Rules:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise PlanError(f"{path}: cannot read: {error}") from error
    return parse_rules(doc)


# --- numbers ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Numbers:
    video_id: str
    published_at: datetime
    views: int
    average_view_percentage: float | None
    likes: int | None
    comments: int | None
    start_hold: float | None
    traffic: dict[str, int]


def _when(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def read(cfg: Config, project: str) -> list[Numbers]:
    """The project's videos in the cache, newest first, with what the plan measures."""
    conn = numbers.connect(cfg)
    try:
        rows = conn.execute(
            "SELECT video_id, published_at, views, average_view_percentage, likes, comments"
            " FROM videos WHERE project = ?",
            (project,),
        ).fetchall()
        traffic: dict[str, dict[str, int]] = {}
        for vid, source, views in conn.execute(
            "SELECT t.video_id, t.source, t.views FROM traffic t"
            " JOIN videos v USING (video_id) WHERE v.project = ?",
            (project,),
        ):
            traffic.setdefault(vid, {})[source] = views
        start: dict[str, float] = {}
        for vid, ratio in conn.execute(
            "SELECT r.video_id, r.audience_watch_ratio FROM retention r"
            " JOIN videos v USING (video_id) WHERE v.project = ? AND r.elapsed_ratio >= ?"
            " ORDER BY r.video_id, r.elapsed_ratio",
            (project, START_AT),
        ):
            start.setdefault(vid, ratio)
    finally:
        conn.close()
    items = [
        Numbers(vid, _when(at), views, avp, likes, comments, start.get(vid), traffic.get(vid, {}))
        for vid, at, views, avp, likes, comments in rows
    ]
    return sorted(items, key=lambda n: n.published_at, reverse=True)


def measure(videos: list[Numbers]) -> dict[str, float | None]:
    """The numbers the rules read, counted by code; None when the export has none."""

    def median(values: list[float]) -> float | None:
        return round(statistics.median(values), 3) if values else None

    def per100(pairs: list[tuple[int, int]]) -> float | None:
        views = sum(v for _, v in pairs)
        return round(100 * sum(p for p, _ in pairs) / views, 2) if views else None

    traffic = [v.traffic for v in videos if v.traffic]
    all_views = sum(sum(t.values()) for t in traffic)
    return {
        "avp_median": median(
            [v.average_view_percentage for v in videos if v.average_view_percentage is not None]
        ),
        "start_hold_median": median([v.start_hold for v in videos if v.start_hold is not None]),
        "likes_per_100": per100([(v.likes, v.views) for v in videos if v.likes is not None]),
        "comments_per_100": per100(
            [(v.comments, v.views) for v in videos if v.comments is not None]
        ),
        "feed_share": round(sum(t.get("SHORTS", 0) for t in traffic) / all_views, 3)
        if all_views
        else None,
    }


# --- the change ------------------------------------------------------------------------


def check(lever: Lever, change: dict[str, Any], rules: Rules) -> None:
    """Refuse a change that is out of the lever's range, or written as text on a words lever.

    A words lever changes only by `{"brief": <id from the rules>}`; any value there would be
    the producer writing his words. A lever without words changes only by `{"to": value}`
    inside its range, and not to the value it has now.
    """
    if lever.words:
        if set(change) != {"brief"} or change["brief"] not in rules.briefs:
            raise PlanError(
                f"{lever.id}: a words lever changes only by a brief from the rules, "
                f"never by text: refused {change!r}"
            )
        return
    if set(change) != {"to"}:
        raise PlanError(f"{lever.id}: a lever without words changes only by a value: {change!r}")
    if not inside(lever.range, change["to"]):
        raise PlanError(f"{lever.id}: {change['to']!r} is outside {lever.range_text()}")
    if change["to"] == lever.now:
        raise PlanError(f"{lever.id}: {change['to']!r} is the value it has now")


def _stepped(lever: Lever, step: float | dict[str, float]) -> Any:
    now = lever.now
    if isinstance(step, dict):
        if not isinstance(now, dict):
            return None
        return {k: _round(now[k] + step[k]) for k in ("min", "max")}
    if isinstance(now, int | float) and not isinstance(now, bool):
        return _round(now + step)
    return None


def _round(value: float) -> float | int:
    return int(value) if float(value).is_integer() else round(value, 3)


def propose(lever: Lever, rule: Rule) -> dict[str, Any] | None:
    """The change a rule asks of a lever; None when the rule does not fit the lever."""
    if rule.brief is not None:
        return {"brief": rule.brief} if lever.words else None
    if lever.words or rule.step is None:
        return None
    value = _stepped(lever, rule.step)
    return None if value is None else {"to": value}


# --- the plan --------------------------------------------------------------------------


@dataclass
class Item:
    project: str
    status: Status
    videos: int
    numbers: dict[str, float | None]
    lever: str | None = None
    rule: str | None = None
    change: dict[str, Any] | None = None
    reason: str | None = None
    until: str | None = None  # a held lever: the last day of its window
    skipped: list[str] = field(default_factory=list)  # rules that fired but did not fit

    def doc(self, date: str) -> dict[str, Any]:
        return {
            "id": f"{date}-{self.project}",
            "project": self.project,
            "status": self.status,
            "videos": self.videos,
            "numbers": self.numbers,
            "lever": self.lever,
            "rule": self.rule,
            "change": self.change,
            "reason": self.reason,
            "until": self.until,
            "skipped": self.skipped,
        }


def previous(cfg: Config, before: str) -> list[dict[str, Any]]:
    """Earlier plans' items, oldest first (files `records/his/<date>.json` before `before`)."""
    folder = cfg.data / FOLDER
    items: list[dict[str, Any]] = []
    for path in sorted(folder.glob("????-??-??.json")) if folder.is_dir() else []:
        if path.stem >= before:
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise PlanError(f"{path}: cannot read: {error}") from error
        for item in doc.get("items", []):
            items.append({**item, "date": path.stem})
    return items


def held(
    project: str, earlier: list[dict[str, Any]], videos: list[Numbers], today: str, rules: Rules
) -> tuple[str, str] | None:
    """(lever, last day) of the project's last pick when its window is not over yet."""
    picks = [i for i in earlier if i["project"] == project and i["status"] == "change"]
    if not picks:
        return None
    last = picks[-1]
    start = datetime.fromisoformat(last["date"])
    end = (start + timedelta(days=rules.window_days)).date().isoformat()
    since = sum(1 for v in videos if v.published_at.date().isoformat() > last["date"])
    if today >= end or since >= rules.window_videos:
        return None
    return str(last["lever"]), (datetime.fromisoformat(end) - timedelta(days=1)).date().isoformat()


def pick(
    project: ProjectLevers, measured: dict[str, float | None], rules: Rules
) -> tuple[Rule, Lever, dict[str, Any]] | tuple[None, None, list[str]]:
    """The first rule that fires and fits; else the rules that fired but did not fit."""
    skipped = []
    ids = {lever.id for lever in project.levers}
    for rule in rules.rules:
        value = measured.get(rule.metric)
        if value is None or value >= rule.below or rule.lever not in ids:
            continue
        lever = project.lever(rule.lever)
        change = propose(lever, rule)
        if change is None:
            continue
        try:
            check(lever, change, rules)
        except PlanError:
            skipped.append(rule.id)
            continue
        return rule, lever, change
    return None, None, skipped


def task(
    project: ProjectLevers,
    lever: Lever,
    rule: Rule,
    change: dict[str, Any],
    measured: dict[str, float | None],
    videos: int,
    rules: Rules,
    note: str | None,
) -> str:
    """The model's input: the pick, the numbers, the lever; no title, post or line."""
    doc = {
        "project": project.name,
        "shared_channel": project.shared_channel,
        "videos_read": videos,
        "numbers": measured,
        "rule": {"id": rule.id, "metric": rule.metric, "below": rule.below},
        "lever": {"id": lever.id, "what": lever.what, "now": lever.now, "words": lever.words},
        "change": {"brief": rules.briefs[change["brief"]]} if "brief" in change else change,
        "window": {"days": rules.window_days, "videos": rules.window_videos},
    }
    text = f"## The pick\n\n```json\n{json.dumps(doc, indent=2, ensure_ascii=False)}\n```\n"
    if note:
        text += f"\n## The project's own weekly note\n\n{note}\n"
    return text


def note_text(path: Path | None) -> str | None:
    """The project's newest weekly note (a file, or the newest `*.md` in a folder)."""
    if path is None or not path.exists():
        return None
    if path.is_dir():
        notes = sorted(path.glob("*.md"))
        if not notes:
            return None
        path = notes[-1]
    return path.read_text(encoding="utf-8")[:4000]


def plan_project(
    cfg: Config,
    project: ProjectLevers,
    asker: Asker,
    today: str,
    earlier: list[dict[str, Any]],
    rules: Rules,
) -> Item:
    every = read(cfg, project.name)
    recent = every[: rules.recent]
    measured = measure(recent)
    if len(recent) < rules.min_videos:
        return Item(project.name, "not-enough-data", len(recent), measured)
    hold = held(project.name, earlier, every, today, rules)
    if hold is not None:
        return Item(project.name, "hold", len(recent), measured, lever=hold[0], until=hold[1])
    rule, lever, found = pick(project, measured, rules)
    if rule is None or lever is None or not isinstance(found, dict):
        skipped = found if isinstance(found, list) else []
        return Item(project.name, "keep", len(recent), measured, skipped=skipped)
    check(lever, found, rules)
    note = note_text(cfg.project(project.name).note)
    answer = asker.ask(JOB, task(project, lever, rule, found, measured, len(recent), rules, note))
    reason = str(answer.get("reason", "")).strip()
    if not reason or len(reason) > rules.max_reason_chars:
        raise PlanError(
            f"{project.name}: the reason must be 1..{rules.max_reason_chars} characters"
        )
    return Item(
        project.name, "change", len(recent), measured, lever.id, rule.id, found, reason
    )  # fmt: skip


@dataclass
class Plan:
    date: str
    items: list[Item]
    path: Path | None = None

    def doc(self) -> dict[str, Any]:
        return {"date": self.date, "items": [i.doc(self.date) for i in self.items]}


def _live(cfg: Config, lever_map: LeverMap, name: str) -> ProjectLevers:
    """The project's levers, `now` read from its checkout when the config names one (T24)."""
    project = lever_map.project(cfg.project(name).name)
    checkout = cfg.project(name).checkout
    return live(project, checkout) if checkout is not None and checkout.is_dir() else project


def run(
    cfg: Config,
    lever_map: LeverMap,
    asker: Asker,
    now: datetime,
    names: list[str] | None = None,
    rules: Rules | None = None,
) -> Plan:
    """This week's plan for the named projects, or every project of kind "his"."""
    rules = rules or load_rules()
    wanted = names or [p.name for p in cfg.projects if p.kind == "his"]
    projects = [_live(cfg, lever_map, name) for name in wanted]
    numbers.refresh(cfg, wanted)
    today = now.date().isoformat()
    earlier = previous(cfg, today)
    return Plan(today, [plan_project(cfg, p, asker, today, earlier, rules) for p in projects])


def write(cfg: Config, plan: Plan) -> Path:
    """Keep the plan: `records/his/<date>.json`; a second run the same day replaces it."""
    folder = cfg.data / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{plan.date}.json"
    path.write_text(json.dumps(plan.doc(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    plan.path = path
    return path


def _value(value: Any) -> str:
    if isinstance(value, dict):
        return f"{value['min']}–{value['max']}"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value)


def lines(plan: Plan, lever_map: LeverMap, rules: Rules | None = None) -> list[str]:
    """The plan as lines of the weekly report, in Ukrainian."""
    rules = rules or load_rules()
    out = ["Ріст його проєктів:"]
    for item in plan.items:
        name = NAMES.get(item.project, item.project)
        if item.status == "not-enough-data":
            out.append(f"{name}: замало даних ({item.videos} відео, треба {rules.min_videos}).")
        elif item.status == "hold":
            out.append(f"{name}: тримаю {item.lever} до {item.until}, інше не чіпаю.")
        elif item.status == "keep":
            out.append(f"{name}: цього тижня нічого не міняю, правила не вказали важіль.")
        else:
            assert item.lever is not None and item.change is not None
            if "brief" in item.change:
                what = f"бриф письменнику проєкту: {rules.briefs[item.change['brief']]}"
            else:
                lever = lever_map.project(item.project).lever(item.lever)
                what = f"{_value(lever.now)} → {_value(item.change['to'])}"
            out.append(f"{name}: важіль {item.lever} ({what}). {item.reason}")
    return out
