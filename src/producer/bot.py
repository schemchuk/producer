"""The producer's own Telegram bot "продюсер" (T07, ADR 008).

Built on the brain's Telegram client: it serves one chat, his (`PRODUCER_OWNER_CHAT_ID`);
updates from any other chat are dropped by the client. The bot sends reports and proposals
with "так / ні" buttons. A proposal stays open 7 days; silence means "ні".

Proposals live in `records/proposals.json` of the data clone (private, in git); the polling
offset in `cache/bot-state.json` (not in git). Every change of the proposals file is made
under a file lock, so the weekly run and the polling service never write over each other.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from brain.telegram import Buttons, Config, TelegramError, Update, load_env

from producer import learning
from producer.config import REPO_ROOT

ENV_FILE = REPO_ROOT / ".env"
PROPOSALS = Path("records") / "proposals.json"
REPLIES = Path("records") / "replies.jsonl"
STATE = Path("cache") / "bot-state.json"
OPEN_FOR = timedelta(days=7)
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")

YES, NO = "так", "ні"
HELP = (
    "Я продюсер студії. Пишу сюди звіти про якість відео і пропозиції з кнопками "
    "«так / ні». Пропозиція чекає 7 днів, мовчання означає «ні»."
)


class Chat(Protocol):
    """What the bot needs from Telegram; `brain.telegram.Telegram` has it all."""

    def send_message(self, text: str, buttons: Buttons | None = None) -> int: ...
    def edit_message(self, message_id: int, text: str, buttons: Buttons | None = None) -> None: ...
    def answer_button(self, callback_id: str, text: str = "") -> None: ...


class Poll(Protocol):
    def get_updates(
        self, offset: int | None = None, timeout: int = 25
    ) -> tuple[list[Update], int]: ...


def load_config(path: Path = ENV_FILE, environ: Mapping[str, str] | None = None) -> Config:
    """Token and owner chat id from the environment, falling back to the .env file."""
    env = os.environ if environ is None else environ
    file_values = load_env(path)

    def get(name: str) -> str:
        value = env.get(name) or file_values.get(name)
        if not value:
            raise TelegramError(f"{name} is not set (environment or {path})")
        return value

    token = get("PRODUCER_BOT_TOKEN")
    try:
        chat_id = int(get("PRODUCER_OWNER_CHAT_ID"))
    except ValueError as error:
        raise TelegramError("PRODUCER_OWNER_CHAT_ID must be a number") from error
    return Config(token=token, chat_id=chat_id)


@dataclass
class Proposal:
    id: str
    text: str
    message_id: int
    sent_at: str  # UTC, ISO 8601
    status: str = "open"  # open, так, ні
    decided_at: str | None = None
    how: str | None = None  # "button" or "silence"


def _stamp(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def buttons(proposal_id: str) -> Buttons:
    return [[(YES, f"p:{proposal_id}:y"), (NO, f"p:{proposal_id}:n")]]


def _closed_text(p: Proposal) -> str:
    if p.how == "silence":
        return f"{p.text}\n\nМинуло 7 днів без відповіді: {NO}."
    return f"{p.text}\n\nТвоя відповідь: {p.status}."


class Store:
    """Proposals in the data clone, read and written under a lock."""

    def __init__(self, data: Path) -> None:
        self.path = data / PROPOSALS
        self._lock = self.path.with_name(".proposals.lock")

    @contextmanager
    def edit(self) -> Iterator[dict[str, Proposal]]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            items = self._read()
            yield items
            body = {"proposals": [asdict(p) for p in items.values()]}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", "utf-8")
            tmp.replace(self.path)

    def all(self) -> dict[str, Proposal]:
        return self._read()

    def _read(self) -> dict[str, Proposal]:
        if not self.path.exists():
            return {}
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return {p["id"]: Proposal(**p) for p in raw.get("proposals", [])}


def send_report(
    chat: Chat,
    text: str,
    kind: learning.Kind = "report",
    now: datetime | None = None,
    period: learning.Period | None = None,
) -> int:
    """Send a message of `kind`; during the learning month only "working" and "request"."""
    learning.allow(kind, (now or datetime.now(UTC)).date(), period)
    return chat.send_message(text)


def send_proposal(
    chat: Chat,
    store: Store,
    proposal_id: str,
    text: str,
    now: datetime,
    period: learning.Period | None = None,
) -> Proposal:
    """Send a proposal with "так / ні"; an id is sent once; refused in the learning month."""
    if not _ID.match(proposal_id):
        raise ValueError(f"proposal id must match {_ID.pattern}: {proposal_id!r}")
    learning.allow("proposal", now.date(), period)
    with store.edit() as items:
        if proposal_id in items:
            raise ValueError(f"proposal {proposal_id!r} was already sent")
        message_id = chat.send_message(text, buttons(proposal_id))
        proposal = Proposal(proposal_id, text, message_id, _stamp(now))
        items[proposal_id] = proposal
    return proposal


def expire(chat: Chat, store: Store, now: datetime) -> list[Proposal]:
    """Close every proposal open 7 days or longer as "ні" (silence)."""
    closed = []
    with store.edit() as items:
        for p in items.values():
            if p.status == "open" and now - _parse(p.sent_at) >= OPEN_FOR:
                p.status, p.decided_at, p.how = NO, _stamp(now), "silence"
                chat.edit_message(p.message_id, _closed_text(p))
                closed.append(p)
    return closed


def keep_reply(data: Path, update: Update, now: datetime) -> None:
    """His free-text message (an answer to a question the producer or a session asked him) is
    kept as a line of `records/replies.jsonl`, unread, for the next session to read."""
    path = data / REPLIES
    path.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "at": _stamp(now),
        "update_id": update.update_id,
        "text": update.text.strip(),
        "read": False,
    }
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(line, ensure_ascii=False) + "\n")


def unread_replies(data: Path, mark: bool = True) -> list[dict[str, Any]]:
    """His kept replies not yet read; `mark` sets them read."""
    path = data / REPLIES
    if not path.is_file():
        return []
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    fresh = [r for r in rows if not r.get("read")]
    if mark and fresh:
        for r in fresh:
            r["read"] = True
        tmp = path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
        tmp.replace(path)
    return fresh


def help_text(now: datetime, period: learning.Period | None = None) -> str:
    period = period or learning.load()
    if not period.active(now.date()):
        return HELP
    return (
        f"{HELP}\nЗараз місяць навчання, до {period.end:%d.%m.%Y}: пишу лише, що працюю, "
        "і коли потрібен ти."
    )


def handle(
    chat: Chat, store: Store, update: Update, now: datetime, period: learning.Period | None = None
) -> None:
    """One update from his chat (the client already dropped every other chat)."""
    text = update.text.strip()
    if update.kind == "text" and text and not text.startswith("/") and not update.forwarded:
        keep_reply(store.path.parent.parent, update, now)
        chat.send_message("Записав твою відповідь, сесія її прочитає.")
        return
    if update.kind != "button":
        chat.send_message(help_text(now, period))
        return
    match = re.fullmatch(r"p:([a-z0-9-]+):([yn])", update.data)
    if match is None:
        chat.answer_button(update.callback_id, "Не знаю такої кнопки.")
        return
    proposal_id, answer = match[1], YES if match[2] == "y" else NO
    with store.edit() as items:
        p = items.get(proposal_id)
        if p is None:
            chat.answer_button(update.callback_id, "Такої пропозиції нема.")
            return
        if p.status == "open" and now - _parse(p.sent_at) >= OPEN_FOR:
            p.status, p.decided_at, p.how = NO, _stamp(now), "silence"
            chat.edit_message(p.message_id, _closed_text(p))
            chat.answer_button(update.callback_id, "Минуло 7 днів: це вже «ні».")
            return
        if p.status != "open":
            chat.answer_button(update.callback_id, f"Уже вирішено: {p.status}.")
            return
        p.status, p.decided_at, p.how = answer, _stamp(now), "button"
        chat.edit_message(p.message_id, _closed_text(p))
        chat.answer_button(update.callback_id, f"Записав: {answer}.")


def _offset(path: Path) -> int | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("offset")
    except (OSError, ValueError):
        return None
    return value if isinstance(value, int) else None


def serve(
    chat: Chat,
    poll: Poll,
    data: Path,
    stop: threading.Event,
    clock: Any = lambda: datetime.now(UTC),
    after: Callable[[datetime], object] | None = None,
) -> None:
    """Long polling until `stop` is set: expire old proposals, then handle new updates.

    `after` runs once a round, after the answers were recorded (actions waiting for "так").
    """
    store, state = Store(data), data / STATE
    offset = _offset(state)
    while not stop.is_set():
        expire(chat, store, clock())
        try:
            updates, offset = poll.get_updates(offset)
        except TelegramError:
            stop.wait(5)
            continue
        for update in updates:
            handle(chat, store, update, clock())
        if after is not None:
            try:
                after(clock())
            except Exception as error:  # the bot keeps serving; the journal shows why
                print(f"after-round job failed: {error}", file=sys.stderr)
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"offset": offset}), encoding="utf-8")


def menu() -> Sequence[tuple[str, str]]:
    return [("start", "що я роблю")]
