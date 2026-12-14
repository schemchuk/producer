"""Apply and undo a growth change in his projects (T24, ADR 013, spec F9, AC6, AC7, AC14).

`apply(<plan-id>)` takes one "change" item of the weekly plan (`records/his/<date>.json`,
T21) and makes it a PR in the project's own repo: a git worktree from `origin/main` (the live
checkout commits on `main` by its service and is never touched while the change is made),
the lever's keys set in its `growth.yaml`, the project's own checks run there, one commit,
a PR with the numbers it rests on, merged once its CI is green. Then the live checkout pulls
`main` (only when it is clean and on `main`), the change is logged in `records/actions.json`
(ids `his-NNNN`) and reported in Telegram. `undo(<id>)` puts the old values back the same way.

A change the project's own checks or CI refuse is `BLOCKED` (T31), not closed: he hears one
plain line (project, lever, the failing test, that the producer writes the project's task),
the reason stays in the log, and the daily run tries it again until its plan's week is over.

A words lever is set only to a brief from the plan rules, into a `briefs.*` key: the
producer never writes his lines, titles or posts. A lever his project's rules guard
(`his_ok`) or a change with a legal doubt waits for his "так" first.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

import yaml

from producer import bot, learning, levers, plan
from producer.config import Config
from producer.grow import BLOCKED, DONE, REFUSED, UNDONE, WAITS, Action, Log, _stamp
from producer.levers import Lever, LeverError, LeverMap, inside, keys, now_of

PREFIX = "his-"
_KEY = re.compile(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*$")


class ApplyError(Exception):
    """The change cannot be made or undone; the reason is said in plain words."""


class ChecksFailed(ApplyError):
    """The project's own checks or its CI refused the change (T31): worth trying again.

    `failing` names what failed (pytest test ids, or CI check names), for his one line.
    """

    def __init__(self, text: str, failing: list[str]) -> None:
        super().__init__(text)
        self.failing = failing


WEEK = timedelta(days=7)  # a plan item is tried for its plan's week (T31)
_PYTEST_FAILED = re.compile(r"^(?:FAILED|ERROR) (\S+?)(?: - .*)?$")


def failing_tests(output: str) -> list[str]:
    """The test ids pytest names in its short summary (`FAILED tests/a.py::t - why`)."""
    found: list[str] = []
    for line in output.splitlines():
        m = _PYTEST_FAILED.match(line.strip())
        name = m.group(1).removeprefix("tests/") if m else None
        if name and name not in found:
            found.append(name)
    return found


class Hub(Protocol):
    """The project's GitHub: a PR, its CI, its merge (gh in real runs, a fake in tests)."""

    def open_pr(self, repo: str, branch: str, title: str, body: str) -> str: ...
    def wait_green(self, repo: str, pr: str) -> str | None: ...  # None: green; else why not
    def merge(self, repo: str, pr: str) -> None: ...
    def close(self, repo: str, pr: str, why: str) -> None: ...


@dataclass(frozen=True)
class Target:
    """Where a project's change is made: its live checkout and the checks it must pass."""

    name: str
    repo: str  # owner/name on GitHub
    checkout: Path
    checks: tuple[str, ...]


def target(cfg: Config, lever_map: LeverMap, name: str) -> Target:
    project = cfg.project(name)
    if project.checkout is None:
        raise ApplyError(f"project {name!r} has no checkout in the config")
    if not project.checks:
        raise ApplyError(f"project {name!r} names no checks in the config: nothing would test it")
    return Target(name, lever_map.project(name).repo, project.checkout, project.checks)


# --- growth.yaml, edited line by line so its comments stay -----------------------------


def get(doc: Any, key: str) -> Any:
    try:
        return levers.get(doc, key)
    except LeverError as error:
        raise ApplyError(str(error)) from None


def _set(doc: Any, key: str, value: Any) -> None:
    *parents, last = key.split(".")
    node = doc
    for part in parents:
        node = node[part]
    node[last] = value


def _flow(value: Any) -> str:
    """One value as YAML flow text (JSON is YAML; strings stay double-quoted)."""
    return json.dumps(value, ensure_ascii=False)


def _line(lines: list[str], key: str) -> int:
    """The index of the line that holds `key` (dotted, in block mappings)."""
    start, end, parent = 0, len(lines), -1
    found = -1
    for part in key.split("."):
        pattern = re.compile(rf"^\s*{re.escape(part)}:(\s|$)")
        child: int | None = None
        found = -1
        for i in range(start, end):
            text = lines[i]
            if not text.strip() or text.lstrip().startswith("#"):
                continue
            width = len(text) - len(text.lstrip())
            if width <= parent:
                end = i  # the parent's block ends here
                break
            child = width if child is None else child
            if width == child and pattern.match(text):
                found = i
                break
        if found < 0 or child is None:
            raise ApplyError(f"key {key!r} is not a line of its own in the file")
        start, parent = found + 1, child
    return found


def edit(text: str, values: dict[str, Any]) -> str:
    """`text` with each dotted key set to its value; everything else, comments too, kept.

    Refused when a key is not a line of its own (a key inside a flow mapping), or when the
    result reads differently anywhere but at the keys.
    """
    before = yaml.safe_load(text)
    lines = text.splitlines(keepends=True)
    for key, value in values.items():
        if not _KEY.match(key):
            raise ApplyError(f"{key!r} is not a dotted key")
        get(before, key)
        i = _line(lines, key)
        head = lines[i].split(":", 1)[0]
        newline = "\n" if lines[i].endswith("\n") else ""
        lines[i] = f"{head}: {_flow(value)}{newline}"
    result = "".join(lines)
    after = yaml.safe_load(result)
    expected = json.loads(json.dumps(before))
    for key, value in values.items():
        _set(expected, key, value)
    if after != expected:
        raise ApplyError("the edit would change more than the lever's keys: refused")
    return result


def wanted(lever: Lever, change: dict[str, Any], rules: plan.Rules) -> dict[str, Any]:
    """The keys of the lever's file and the values the change sets them to."""
    names = keys(lever)
    if "brief" in change:
        if len(names) != 1 or not names[0].startswith("briefs."):
            raise ApplyError(f"{lever.id}: a brief goes only into one briefs.* key, not {names}")
        return {names[0]: rules.briefs[change["brief"]]}
    value = change["to"]
    if len(names) == 2 and isinstance(value, dict) and set(value) == {"min", "max"}:
        return {names[0]: value["min"], names[1]: value["max"]}
    if len(names) == 1:
        return {names[0]: value}
    raise ApplyError(f"{lever.id}: cannot set {names} to {value!r}")


# --- git and the checks ----------------------------------------------------------------


def _git(where: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(where), *args], capture_output=True, text=True, check=False
    )


def _must(where: Path, *args: str) -> str:
    done = _git(where, *args)
    if done.returncode != 0:
        raise ApplyError(f"git {args[0]}: {(done.stderr or done.stdout).strip()[:300]}")
    return done.stdout.strip()


def run_checks(root: Path, checks: Sequence[str]) -> str | None:
    """Run the project's checks in `root`; None when all pass, else the tail of the failure."""
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}  # the project's own env
    for command in checks:
        try:
            done = subprocess.run(
                shlex.split(command), cwd=root, capture_output=True, text=True, check=False,
                timeout=30 * 60, env=env,
            )  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as error:
            return f"{command}: {error}"
        if done.returncode != 0:
            tail = (done.stdout + done.stderr).strip().splitlines()[-15:]
            return f"{command} failed:\n" + "\n".join(tail)
    return None


def blocked(cfg: Config) -> list[Action]:
    """His-project changes the project's checks refused, still to be tried (T31)."""
    return [a for a in Log(cfg.data).all() if a.id.startswith(PREFIX) and a.status == BLOCKED]


def deliver(checkout: Path) -> str | None:
    """Pull `main` into the live checkout when it is clean and on `main`; else why not."""
    branch = _git(checkout, "branch", "--show-current").stdout.strip()
    if branch != "main":
        return f"живий checkout на гілці {branch or '(немає)'}, не на main"
    if _git(checkout, "status", "--porcelain").stdout.strip():
        return "у живому checkout є незбережені зміни"
    done = _git(checkout, "pull", "-q", "--rebase", "origin", "main")
    if done.returncode != 0:
        _git(checkout, "rebase", "--abort")
        return f"pull не вдався: {done.stderr.strip()[:200]}"
    return None


@dataclass
class Made:
    pr: str
    live: str | None  # None: the live checkout has it; else why not


def _make(
    t: Target,
    lever: Lever,
    action_id: str,
    values_of: Callable[[dict[str, Any]], dict[str, Any]],
    title: str,
    body: Callable[[Any, Any], str],
    hub: Hub,
    workdir: Path,
) -> tuple[Made, dict[str, Any]]:
    """Worktree, edit, checks, commit, PR, green CI, merge, pull. Returns what it found.

    `values_of(old)` gets the values the file holds now and returns those to set; `body(old,
    new)` writes the PR's text from the lever's values before and after.
    """
    _must(t.checkout, "fetch", "-q", "origin", "main")
    branch = f"feat/growth-{action_id}-{lever.id}"
    tree = workdir / f"{t.name}-{action_id}"
    _must(t.checkout, "worktree", "add", "-q", "-b", branch, str(tree), "origin/main")
    pushed = False
    try:
        path = tree / lever.place.file
        text = path.read_text(encoding="utf-8")
        old = {k: get(yaml.safe_load(text), k) for k in keys(lever)}
        new = values_of(old)
        if new == old:
            raise ApplyError(f"{lever.id} is already {_flow(now_of(lever, new))}: nothing to do")
        path.write_text(edit(text, new), encoding="utf-8")
        failed = run_checks(tree, t.checks)
        if failed:
            raise ChecksFailed(
                f"the project's checks failed, nothing sent:\n{failed}",
                failing_tests(failed) or [failed.split(" failed", 1)[0].split(":", 1)[0]],
            )
        _must(tree, "add", "--", lever.place.file)
        _must(tree, "commit", "-q", "-m", title, "-m", f"Producer-Action: {action_id}")
        _must(tree, "push", "-q", "-u", "origin", branch)
        pushed = True
        pr = hub.open_pr(t.repo, branch, title, body(now_of(lever, old), now_of(lever, new)))
        red = hub.wait_green(t.repo, pr)
        if red:
            hub.close(t.repo, pr, red)
            raise ChecksFailed(f"CI of {pr} is not green, PR closed: {red}", [f"CI: {red[:120]}"])
        hub.merge(t.repo, pr)
        pushed = False  # the merge deleted the remote branch
    finally:
        _git(t.checkout, "worktree", "remove", "--force", str(tree))
        _git(t.checkout, "branch", "-q", "-D", branch)
        if pushed:
            _git(t.checkout, "push", "-q", "origin", "--delete", branch)
    return Made(pr, deliver(t.checkout)), {"old": old, "new": new}


# --- the plan item, the log, the messages ----------------------------------------------


def item(cfg: Config, plan_id: str) -> dict[str, Any]:
    date = plan_id[:10]
    path = cfg.data / plan.FOLDER / f"{date}.json"
    if not re.match(r"^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$", plan_id) or not path.is_file():
        raise ApplyError(f"no plan {plan_id!r} (ids: <date>-<project>, `producer his plan`)")
    doc = json.loads(path.read_text(encoding="utf-8"))
    for entry in doc.get("items", []):
        if entry.get("id") == plan_id:
            if entry.get("status") != "change":
                raise ApplyError(f"{plan_id} is {entry.get('status')}: there is nothing to apply")
            return dict(entry)
    raise ApplyError(f"no plan {plan_id!r}")


def _kind(now: datetime) -> learning.Kind:
    return "working" if learning.load().active(now.date()) else "report"


def _say(chat: bot.Chat, text: str, now: datetime) -> None:
    bot.send_report(chat, text, _kind(now), now)


def _numbers(entry: dict[str, Any]) -> str:
    shown = {k: v for k, v in (entry.get("numbers") or {}).items() if v is not None}
    return ", ".join(f"{k} {v}" for k, v in shown.items()) or "немає"


def _body(entry: dict[str, Any], lever: Lever, action_id: str, old: Any, new: Any) -> str:
    rows = "\n".join(
        f"| {k} | {v} |" for k, v in (entry.get("numbers") or {}).items() if v is not None
    )
    return (
        f"Growth change {action_id} from the producer's weekly plan `{entry['id']}` "
        f"(ADR 013 of schemchuk/producer).\n\n"
        f"- Lever: `{lever.id}` ({lever.what})\n- Rule: `{entry.get('rule')}`\n"
        f"- `{lever.place.file}`: `{_flow(old)}` -> `{_flow(new)}`\n"
        f"- Videos read: {entry.get('videos')}\n\n"
        f"| number | value |\n|---|---|\n{rows}\n\n"
        f"Reason (written from the numbers only): {entry.get('reason')}\n\n"
        f"Undo: `producer undo {action_id}` (a revert PR). Words stay the project's own jobs'."
    )


def _live_line(made: Made) -> str:
    if made.live is None:
        return "Живий checkout уже має зміну."
    return f"Живий checkout ще без зміни: {made.live}. Підтягну наступним запуском."


def _value(value: Any) -> str:
    if isinstance(value, dict) and set(value) == {"min", "max"}:
        return f"{value['min']}–{value['max']}"
    return _flow(value)


def _question(entry: dict[str, Any], lever: Lever, why: str) -> str:
    return (
        f"Ріст {plan.NAMES.get(entry['project'], entry['project'])}: важіль {lever.id} "
        f"({_value(lever.now)} → {_value(entry['change'].get('to', entry['change']))}).\n"
        f"Чому: {entry.get('reason')}\nЦифри: {_numbers(entry)}\n"
        f"Питаю, бо {why}. Без твого «так» не роблю."
    )


def _waiting(log: list[Action], plan_id: str) -> Action | None:
    """The plan item's own action still in play: waiting, blocked by checks, or done."""
    for a in log:
        if a.plan == plan_id and a.status in (WAITS, BLOCKED, DONE):
            return a
    return None


def _blocked_line(entry: dict[str, Any], lever: Lever, error: ChecksFailed, until: date) -> str:
    """His one plain line about a change the project's checks refused (T31): no raw output."""
    name = plan.NAMES.get(entry["project"], entry["project"])
    what = ", ".join(error.failing[:3]) + (" та інші" if len(error.failing) > 3 else "")
    return (
        f"Не застосував зміну {name} (важіль {lever.id}): її не пропустили перевірки проєкту "
        f"({what}). Задачу для {name} пишу сам; спробую знову щодня до {until:%d.%m}."
    )


def apply(
    cfg: Config,
    lever_map: LeverMap,
    plan_id: str,
    chat: bot.Chat,
    hub: Hub,
    now: datetime,
    workdir: Path,
    legal_doubt: bool = False,
    rules: plan.Rules | None = None,
) -> Action:
    """Make the plan item's change a merged PR in the project; log and report it."""
    rules = rules or plan.load_rules()
    entry = item(cfg, plan_id)
    lever = lever_map.project(entry["project"]).lever(entry["lever"])
    plan.check(lever, entry["change"], rules)
    if lever.place.in_code or (lever.place.repo and lever.place.repo != lever_map.project(
            entry["project"]).repo):  # fmt: skip
        raise ApplyError(f"{lever.id} lives at {lever.place}: not a growth.yaml lever")
    want = wanted(lever, entry["change"], rules)
    t = target(cfg, lever_map, entry["project"])
    store = bot.Store(cfg.data)
    with Log(cfg.data).edit() as log:
        earlier = _waiting(log, plan_id)
        if earlier is not None and earlier.status == DONE:
            raise ApplyError(f"{plan_id} is already applied as {earlier.id}")
        if earlier is None:
            action = Action(
                id=f"{PREFIX}{len(log) + 1:04d}", channel=entry["project"], field=lever.id,
                old=None, new=_flow(now_of(lever, want)), why=str(entry.get("reason")),
                cost_eur=0.0, legal_doubt=legal_doubt, status=WAITS, at=_stamp(now),
                plan=plan_id,
            )  # fmt: skip
            log.append(action)
        else:
            action = earlier
        reasons = [r for r, on in (("так вимагають правила проєкту", lever.his_ok),
                                   ("є юридичний сумнів", action.legal_doubt)) if on]  # fmt: skip
        if reasons:
            answer = store.all().get(action.id)
            if answer is None:  # never asked (or the question was not sent): ask now
                bot.send_proposal(chat, store, action.id, _question(entry, lever,
                                  " і ".join(reasons)), now)  # fmt: skip
                return action
            if answer.status == "open":
                raise ApplyError(f"{action.id} waits for his «так» (sent {answer.sent_at})")
            if answer.status != bot.YES:
                action.status = REFUSED
                return action
    try:
        made, seen = _make(
            t, lever, action.id, lambda old: want, f"feat: growth lever {lever.id} ({plan_id})",
            lambda old, new: _body(entry, lever, action.id, old, new), hub, workdir,
        )  # fmt: skip
    except ChecksFailed as error:
        was = action.status
        with Log(cfg.data).edit() as log:
            for a in log:
                if a.id == action.id:
                    a.status, a.at = BLOCKED, _stamp(now)
                    a.why = f"{entry.get('reason')} (не пройшло перевірки: {str(error)[:600]})"
                    action = a
        if was != BLOCKED:  # one message per item, not one per daily retry
            last = _plan_date(plan_id) + WEEK - timedelta(days=1)
            _say(chat, _blocked_line(entry, lever, error, last), now)
        return action
    except ApplyError as error:
        with Log(cfg.data).edit() as log:
            for a in log:
                if a.id == action.id:
                    a.status, a.why = REFUSED, f"{a.why} (не зроблено: {str(error)[:300]})"
                    action = a
        _say(chat, f"Не застосував {plan_id} ({lever.id}): {str(error)[:600]}", now)
        raise
    with Log(cfg.data).edit() as log:
        for a in log:
            if a.id == action.id:
                a.old, a.new = _flow(now_of(lever, seen["old"])), _flow(now_of(lever, seen["new"]))
                a.status, a.at, a.pr = DONE, _stamp(now), made.pr
                a.why = str(entry.get("reason"))  # a block before it is over
                action = a
    name = plan.NAMES.get(entry["project"], entry["project"])
    _say(
        chat,
        f"Зробив сам: {name}, важіль {lever.id}: {_value(now_of(lever, seen['old']))} → "
        f"{_value(now_of(lever, seen['new']))}.\nЧому: {entry.get('reason')}\n"
        f"Цифри: {_numbers(entry)}\nPR: {made.pr}\n{_live_line(made)}\n"
        f"Відкат однією командою: producer undo {action.id}",
        now,
    )
    return action


def undo(
    cfg: Config,
    lever_map: LeverMap,
    action_id: str,
    chat: bot.Chat,
    hub: Hub,
    now: datetime,
    workdir: Path,
) -> Action:
    """Put the old values back by a revert PR, merged the same way; log and report it."""
    log = Log(cfg.data).all()
    found = [a for a in log if a.id == action_id]
    if not found:
        raise ApplyError(f"no action {action_id!r}")
    action = found[0]
    if action.field == "edit":  # an ordered title and description (T25)
        from producer import his_edit

        return his_edit.undo(cfg, action, chat, now)
    if action.status != DONE or action.old is None:
        raise ApplyError(f"{action_id} is {action.status}, only a done change is undone")
    later = [a.id for a in log if a.channel == action.channel and a.field == action.field
             and a.status == DONE and a.id > action.id and a.id.startswith(PREFIX)]  # fmt: skip
    if later:
        raise ApplyError(f"{action.field} changed later by {', '.join(later)}: undo that first")
    lever = lever_map.project(action.channel).lever(action.field)
    t = target(cfg, lever_map, action.channel)
    old, new = json.loads(action.old), json.loads(action.new)
    if not lever.words and not inside(lever.range, old):
        raise ApplyError(f"{lever.id}: old value {old!r} is outside {lever.range_text()} now")
    names = keys(lever)
    back = {names[0]: old["min"], names[1]: old["max"]} if len(names) == 2 else {names[0]: old}

    def values_of(seen: dict[str, Any]) -> dict[str, Any]:
        if now_of(lever, seen) != new:
            raise ApplyError(f"{lever.id} is no longer {_flow(new)} in {lever.place.file}")
        return back

    made, _ = _make(
        t, lever, f"{action.id}-undo", values_of, f"revert: growth lever {lever.id} ({action.id})",
        lambda _old, _new: f"Undo of {action.id} ({action.pr}): `{lever.id}` back to "
        f"`{_flow(old)}`.", hub, workdir,
    )  # fmt: skip
    with Log(cfg.data).edit() as items:
        for a in items:
            if a.id == action.id:
                a.status, a.undone_at, a.revert_pr = UNDONE, _stamp(now), made.pr
                action = a
    name = plan.NAMES.get(action.channel, action.channel)
    _say(
        chat,
        f"Відкотив {action.id}: {name}, важіль {lever.id} знову {_value(old)}.\n"
        f"PR: {made.pr}\n{_live_line(made)}",
        now,
    )
    return action


class GitHub:
    """`gh` for the real runs."""

    @staticmethod
    def _gh(*args: str, timeout: int = 120) -> str:
        done = subprocess.run(
            ["gh", *args], capture_output=True, text=True, check=False, timeout=timeout
        )
        if done.returncode != 0:
            why = (done.stderr or done.stdout).strip()[:300]
            raise ApplyError(f"gh {args[0]} {args[1]}: {why}")
        return done.stdout.strip()

    def open_pr(self, repo: str, branch: str, title: str, body: str) -> str:
        return self._gh(
            "pr", "create", "-R", repo, "--head", branch, "--base", "main",
            "--title", title, "--body", body,
        ).splitlines()[-1]  # fmt: skip

    def wait_green(self, repo: str, pr: str) -> str | None:
        try:
            time.sleep(20)  # let the checks register
            done = subprocess.run(
                ["gh", "pr", "checks", pr, "-R", repo, "--watch", "--fail-fast", "-i", "30"],
                capture_output=True, text=True, check=False, timeout=60 * 60,
            )  # fmt: skip
        except subprocess.TimeoutExpired:
            return "CI did not finish within an hour"
        if done.returncode == 0:
            return None
        bad = [line for line in done.stdout.splitlines() if "fail" in line.lower()]
        return "; ".join(bad[:5]) or done.stderr.strip()[:300] or "checks failed"

    def merge(self, repo: str, pr: str) -> None:
        self._gh("pr", "merge", pr, "-R", repo, "--squash", "--delete-branch")

    def close(self, repo: str, pr: str, why: str) -> None:
        self._gh("pr", "close", pr, "-R", repo, "--delete-branch", "--comment", why[:500])


def _plan_date(plan_id: str) -> date:
    return date.fromisoformat(plan_id[:10])


def pending(cfg: Config, today: date) -> list[str]:
    """Plan ids of the newest plan still to apply: "change" items not done or refused.

    An item blocked by the project's checks stays here (T31), but only within its plan's
    week: after that the next plan decides afresh.
    """
    folder = cfg.data / plan.FOLDER
    files = sorted(folder.glob("????-??-??.json")) if folder.is_dir() else []
    if not files or today >= date.fromisoformat(files[-1].stem) + WEEK:
        return []
    doc = json.loads(files[-1].read_text(encoding="utf-8"))
    closed = {a.plan for a in Log(cfg.data).all() if a.plan and a.status in (DONE, REFUSED)}
    return [
        str(i["id"]) for i in doc.get("items", []) if i.get("status") == "change"
        and i.get("id") not in closed
    ]  # fmt: skip
