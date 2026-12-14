"""Grow and fix own channels (T15, spec F6, criteria 6 and 7).

An action changes one setting of an own channel in `records/settings/<channel>.yaml` of the
data clone (the channel's chain reads it). Each action is logged in `records/actions.json`
with the value before and after, reported in Telegram, and undone by `undo(<id>)`.

An action that costs money or carries a legal doubt is not done: it goes to him as "так / ні"
(proposal id = action id) and waits; `settle()` does it after his "так" and drops it after
"ні" or 7 days of silence. Which fields may change and what counts as free is in
`knowledge/grow/actions.yaml`.
"""

from __future__ import annotations

import fcntl
import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

from producer import bot, gate, learning
from producer.config import REPO_ROOT

RULES = REPO_ROOT / "knowledge" / "grow" / "actions.yaml"
LOG = Path("records") / "actions.json"
SETTINGS = Path("records") / "settings"
PREFIX = "act-"
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")

DONE, WAITS, UNDONE, REFUSED = "done", "waits", "undone", "refused"
# A his-project change the project's own checks or CI refused (T31): tried again daily
# for the rest of its plan's week. A "ні" of his stays REFUSED and is never tried again.
BLOCKED = "blocked"


class GrowError(Exception):
    """The action cannot be done or undone; the reason is said in plain words."""


@dataclass(frozen=True)
class Rules:
    fields: dict[str, str]  # field -> Ukrainian label
    free_up_to_eur: float


def load_rules(path: Path = RULES) -> Rules:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    fields = doc.get("fields") if isinstance(doc, dict) else None
    free = doc.get("free_up_to_eur") if isinstance(doc, dict) else None
    if (
        not isinstance(fields, dict)
        or not fields
        or not all(
            isinstance(k, str) and _NAME.match(k) and isinstance(v, str) for k, v in fields.items()
        )
    ):
        raise GrowError(f"{path}: 'fields' maps a short latin name to its label")
    if not isinstance(free, int | float) or free < 0:
        raise GrowError(f"{path}: 'free_up_to_eur' must be a number, 0 or more")
    return Rules(dict(fields), float(free))


@dataclass
class Action:
    id: str
    channel: str
    field: str
    old: str | None
    new: str
    why: str
    cost_eur: float
    legal_doubt: bool
    status: str  # done, waits, undone, refused, blocked
    at: str  # UTC, ISO 8601
    undone_at: str | None = None
    # A growth change in his projects (T24, `producer.his`): the plan item, the PRs.
    plan: str | None = None
    pr: str | None = None
    revert_pr: str | None = None


def _stamp(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Log:
    """The action log in the data clone, read and written under a lock."""

    def __init__(self, data: Path) -> None:
        self.path = data / LOG
        self._lock = self.path.with_name(".actions.lock")

    @contextmanager
    def edit(self) -> Iterator[list[Action]]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            items = self.all()
            yield items
            body = {"actions": [asdict(a) for a in items]}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", "utf-8")
            tmp.replace(self.path)

    def all(self) -> list[Action]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return [Action(**a) for a in raw.get("actions", [])]


def settings(data: Path, channel: str) -> dict[str, str]:
    path = data / SETTINGS / f"{channel}.yaml"
    if not path.exists():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(doc, dict):
        raise GrowError(f"{path}: must map a setting to its value")
    return {str(k): str(v) for k, v in doc.items()}


def _write(data: Path, channel: str, values: dict[str, str]) -> None:
    path = data / SETTINGS / f"{channel}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump(dict(sorted(values.items())), allow_unicode=True, sort_keys=False)
    path.write_text(body, encoding="utf-8")


def _set(data: Path, channel: str, field: str, value: str | None) -> None:
    values = settings(data, channel)
    if value is None:
        values.pop(field, None)
    else:
        values[field] = value
    _write(data, channel, values)


def _label(rules: Rules, field: str) -> str:
    base, _, name = field.partition("/")
    return f"{rules.fields[base]} «{name}»" if name else rules.fields[base]


def _check(data: Path, channel: str, field: str, value: str, rules: Rules) -> None:
    own = {c.id for c in gate.check(data).channels}
    if channel not in own:
        raise GrowError(f"{channel!r} is not an own channel (known: {', '.join(own) or 'none'})")
    base, slash, name = field.partition("/")
    if base not in rules.fields or (slash and not _NAME.match(name)):
        allowed = ", ".join(rules.fields)
        raise GrowError(f"{field!r} is not a channel setting; settings: {allowed} (or <f>/<name>)")
    if not value.strip() or "\n" in value:
        raise GrowError("the new value must be one non-empty line")


def _report(a: Action, rules: Rules) -> str:
    old = f"«{a.old}»" if a.old is not None else "(не було)"
    return (
        f"Зробив сам: канал {a.channel}, {_label(rules, a.field)}: {old} → «{a.new}».\n"
        f"Чому: {a.why}\nВідкат однією командою: producer undo {a.id}"
    )


def _question(a: Action, rules: Rules) -> str:
    reasons = []
    if a.cost_eur > rules.free_up_to_eur:
        reasons.append(f"коштує {a.cost_eur:.2f} EUR")
    if a.legal_doubt:
        reasons.append("є юридичний сумнів")
    old = f"«{a.old}»" if a.old is not None else "(не було)"
    return (
        f"Дія на каналі {a.channel}: {_label(rules, a.field)}: {old} → «{a.new}».\n"
        f"Чому: {a.why}\nПитаю, бо {' і '.join(reasons)}. Без твого «так» не роблю."
    )


def act(
    data: Path,
    channel: str,
    field: str,
    value: str,
    why: str,
    chat: bot.Chat,
    now: datetime,
    cost_eur: float = 0.0,
    legal_doubt: bool = False,
    rules: Rules | None = None,
) -> Action:
    """Do the action and report it, or ask him first when it costs money or has a doubt."""
    rules = rules or load_rules()
    _check(data, channel, field, value, rules)
    if cost_eur < 0:
        raise GrowError("cost cannot be below 0")
    if not why.strip():
        raise GrowError("say why: every action is reported with its reason")
    ask = cost_eur > rules.free_up_to_eur or legal_doubt
    learning.allow("proposal" if ask else "report", now.date())
    with Log(data).edit() as log:
        action = Action(
            id=f"{PREFIX}{len(log) + 1:04d}",
            channel=channel,
            field=field,
            old=settings(data, channel).get(field),
            new=value.strip(),
            why=" ".join(why.split()),
            cost_eur=round(cost_eur, 2),
            legal_doubt=legal_doubt,
            status=WAITS if ask else DONE,
            at=_stamp(now),
        )
        if action.old == action.new:
            raise GrowError(f"{channel} {field} is already «{action.new}»: nothing to change")
        if ask:
            bot.send_proposal(chat, bot.Store(data), action.id, _question(action, rules), now)
        else:
            _set(data, channel, field, action.new)
        log.append(action)
    if not ask:
        bot.send_report(chat, _report(action, rules), "report", now)
    return action


def settle(data: Path, chat: bot.Chat, now: datetime, rules: Rules | None = None) -> list[Action]:
    """Do each waiting action he said "так" to; drop those he said "ні" to (or kept silent)."""
    answers = bot.Store(data).all()
    rules = rules or load_rules()
    changed: list[Action] = []
    with Log(data).edit() as log:
        for a in log:
            answer = answers.get(a.id)
            if a.status != WAITS or answer is None or answer.status == "open":
                continue
            if answer.status != bot.YES:
                a.status = REFUSED
            elif settings(data, a.channel).get(a.field) != a.old:
                a.status = REFUSED
                a.why += " (не зробив: налаштування змінилось, поки чекав)"
            else:
                _set(data, a.channel, a.field, a.new)
                a.status, a.at = DONE, _stamp(now)
            changed.append(a)
    for a in changed:
        if a.status == DONE:
            bot.send_report(chat, _report(a, rules), "report", now)
    return changed


def undo(
    data: Path, chat: bot.Chat, now: datetime, action_id: str | None = None,
    rules: Rules | None = None,
) -> Action:  # fmt: skip
    """Put the old value back: the given action, or the latest one done."""
    rules = rules or load_rules()
    learning.allow("report", now.date())
    with Log(data).edit() as log:
        done = [a for a in log if a.status == DONE and a.id.startswith(PREFIX)]
        if action_id is None:
            if not done:
                raise GrowError("no action to undo")
            action = done[-1]
        else:
            found = [a for a in log if a.id == action_id]
            if not found:
                raise GrowError(f"no action {action_id!r}")
            action = found[0]
            if not action.id.startswith(PREFIX):
                raise GrowError(f"{action_id} is not a channel action")
            if action.status != DONE:
                raise GrowError(f"{action_id} is {action.status}, only a done action is undone")
        later = [a.id for a in done if a.channel == action.channel and a.field == action.field
                 and a.id > action.id]  # fmt: skip
        if later:
            raise GrowError(f"{action.field} changed later by {', '.join(later)}: undo that first")
        if settings(data, action.channel).get(action.field) != action.new:
            raise GrowError(f"{action.channel} {action.field} is no longer «{action.new}»")
        _set(data, action.channel, action.field, action.old)
        action.status, action.undone_at = UNDONE, _stamp(now)
    old = f"«{action.old}»" if action.old is not None else "(не було)"
    text = (
        f"Відкотив {action.id}: канал {action.channel}, {_label(rules, action.field)} знову {old}."
    )
    bot.send_report(chat, text, "report", now)
    return action
