import configparser
import json
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from brain.telegram import Buttons, Config, Telegram, TelegramError, Update

from producer import bot

OWNER = 111
NOW = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
DEPLOY = Path(__file__).resolve().parents[1] / "deploy"


class FakeChat:
    def __init__(self) -> None:
        self.sent: list[tuple[str, Buttons | None]] = []
        self.edited: dict[int, str] = {}
        self.answered: list[str] = []

    def send_message(self, text: str, buttons: Buttons | None = None) -> int:
        self.sent.append((text, buttons))
        return 100 + len(self.sent)

    def edit_message(self, message_id: int, text: str, buttons: Buttons | None = None) -> None:
        self.edited[message_id] = text

    def answer_button(self, callback_id: str, text: str = "") -> None:
        self.answered.append(text)


def _press(data: str, update_id: int = 1) -> Update:
    return Update(update_id=update_id, kind="button", callback_id="cb", data=data)


@pytest.fixture
def store(tmp_path: Path) -> bot.Store:
    return bot.Store(tmp_path)


def test_a_proposal_goes_out_with_yes_and_no(store: bot.Store) -> None:
    chat = FakeChat()
    p = bot.send_proposal(chat, store, "first-channel", "Відкрити канал?", NOW)
    [(text, buttons)] = chat.sent
    assert text == "Відкрити канал?"
    assert buttons == [[("так", "p:first-channel:y"), ("ні", "p:first-channel:n")]]
    assert store.all()["first-channel"].status == "open"
    assert p.message_id == 101


def test_an_id_is_sent_once_and_must_be_short(store: bot.Store) -> None:
    chat = FakeChat()
    bot.send_proposal(chat, store, "a", "x", NOW)
    with pytest.raises(ValueError, match="already sent"):
        bot.send_proposal(chat, store, "a", "x", NOW)
    with pytest.raises(ValueError, match="must match"):
        bot.send_proposal(chat, store, "Not Valid", "x", NOW)


@pytest.mark.parametrize(("data", "answer"), [("p:a:y", "так"), ("p:a:n", "ні")])
def test_a_button_decides_once(store: bot.Store, data: str, answer: str) -> None:
    chat = FakeChat()
    bot.send_proposal(chat, store, "a", "Пропозиція", NOW)
    bot.handle(chat, store, _press(data), NOW + timedelta(hours=1))
    p = store.all()["a"]
    assert (p.status, p.how) == (answer, "button")
    assert chat.edited[101].endswith(f"Твоя відповідь: {answer}.")
    bot.handle(chat, store, _press("p:a:y"), NOW + timedelta(hours=2))
    assert store.all()["a"].status == answer
    assert chat.answered[-1] == f"Уже вирішено: {answer}."


def test_silence_for_seven_days_is_no(store: bot.Store) -> None:
    chat = FakeChat()
    bot.send_proposal(chat, store, "a", "Пропозиція", NOW)
    assert bot.expire(chat, store, NOW + timedelta(days=6, hours=23)) == []
    [closed] = bot.expire(chat, store, NOW + timedelta(days=7))
    assert (closed.status, closed.how) == ("ні", "silence")
    assert "Минуло 7 днів" in chat.edited[101]


def test_a_late_button_is_no(store: bot.Store) -> None:
    chat = FakeChat()
    bot.send_proposal(chat, store, "a", "Пропозиція", NOW)
    bot.handle(chat, store, _press("p:a:y"), NOW + timedelta(days=8))
    assert store.all()["a"].status == "ні"
    assert chat.answered == ["Минуло 7 днів: це вже «ні»."]


def test_unknown_buttons_and_text(store: bot.Store) -> None:
    chat = FakeChat()
    bot.handle(chat, store, _press("p:nope:y"), NOW)
    bot.handle(chat, store, _press("rubbish"), NOW)
    bot.handle(chat, store, Update(update_id=3, kind="text", text="/start"), NOW)
    assert chat.answered == ["Такої пропозиції нема.", "Не знаю такої кнопки."]
    assert chat.sent == [(bot.HELP, None)]


def test_his_text_answer_is_kept_and_read_once(store: bot.Store) -> None:
    chat = FakeChat()
    data = store.path.parent.parent
    bot.handle(chat, store, Update(update_id=4, kind="text", text=" так "), NOW)
    bot.handle(
        chat, store, Update(update_id=5, kind="text", text="пересланий", forwarded=True), NOW
    )
    assert [t for t, _ in chat.sent][0].startswith("Записав")
    assert chat.sent[1] == (bot.HELP, None)  # a forwarded message is not his answer
    rows = bot.unread_replies(data)
    assert [r["text"] for r in rows] == ["так"]
    assert bot.unread_replies(data) == []


def _update(update_id: int, chat_id: int, data: str) -> dict[str, Any]:
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb{update_id}",
            "data": data,
            "message": {"message_id": 101, "chat": {"id": chat_id}},
        },
    }


def test_serve_ignores_a_foreign_chat_through_the_brains_client(tmp_path: Path) -> None:
    """The real `brain.telegram` client on a fake Telegram: a stranger's press does nothing."""
    store = bot.Store(tmp_path)
    bot.send_proposal(FakeChat(), store, "a", "Пропозиція", NOW)
    stop = threading.Event()
    calls: list[str] = []

    def telegram_api(request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        calls.append(method)
        if method == "getUpdates":
            stop.set()
            result: Any = [_update(1, 999, "p:a:y"), _update(2, OWNER, "p:a:n")]
        else:
            result = True
        return httpx.Response(200, json={"ok": True, "result": result})

    with Telegram(Config("t0ken", OWNER), transport=httpx.MockTransport(telegram_api)) as tg:
        bot.serve(tg, tg, tmp_path, stop, clock=lambda: NOW + timedelta(hours=1))
    assert store.all()["a"].status == "ні"  # the owner's press, not the stranger's "так"
    assert calls.count("answerCallbackQuery") == 1
    assert json.loads((tmp_path / bot.STATE).read_text())["offset"] == 3


def test_config_needs_the_token_and_a_numeric_owner(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("PRODUCER_BOT_TOKEN=x\nPRODUCER_OWNER_CHAT_ID=42\n", encoding="utf-8")
    assert bot.load_config(env, environ={}) == Config("x", 42)
    with pytest.raises(TelegramError, match="must be a number"):
        bot.load_config(env, environ={"PRODUCER_OWNER_CHAT_ID": "me"})
    with pytest.raises(TelegramError, match="PRODUCER_BOT_TOKEN is not set"):
        bot.load_config(tmp_path / "none", environ={})


def _unit(name: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read(DEPLOY / name, encoding="utf-8")
    return parser


def test_units_run_from_the_live_clone_and_the_timer_catches_up() -> None:
    live = "%h/.local/share/producer"
    bot_unit, weekly, timer = (
        _unit("producer-bot.service"),
        _unit("producer-weekly.service"),
        _unit("producer-weekly.timer"),
    )
    assert bot_unit["Service"]["ExecStart"] == f"{live}/.venv/bin/producer bot"
    assert weekly["Service"]["ExecStart"] == f"{live}/.venv/bin/producer weekly"
    assert weekly["Service"]["Type"] == "oneshot"
    assert timer["Timer"]["Persistent"] == "true"
    assert timer["Timer"]["OnCalendar"].startswith("Mon ")
    assert timer["Install"]["WantedBy"] == "timers.target"


def test_daily_findings_run_before_the_director_learns() -> None:
    live = "%h/.local/share/producer"
    service, timer = _unit("producer-findings.service"), _unit("producer-findings.timer")
    assert service["Service"]["ExecStart"] == f"{live}/.venv/bin/producer daily-findings"
    assert service["Service"]["Type"] == "oneshot"
    when = timer["Timer"]["OnCalendar"]
    assert when == "*-*-* 08:30:00"
    delay = int(timer["Timer"]["RandomizedDelaySec"].removesuffix("min"))
    assert 30 + delay < 45  # the director learns at 09:15 (its T21)
    assert timer["Timer"]["Persistent"] == "true"
    assert timer["Install"]["WantedBy"] == "timers.target"
