"""Channel actions (T15, spec F6): done alone, reported, undone by one command (AC6, AC7)."""

import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from brain.telegram import Update

from producer import bot, grow, learning
from test_bot import FakeChat

NOW = datetime(2027, 3, 2, 10, 0, tzinfo=UTC)
CH = "channel-wild-tales"


def _data(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    with bot.Store(data).edit() as items:  # he said так: an own channel from now on
        items[CH] = bot.Proposal(CH, "page", 1, "2027-01-05T09:00:00Z", bot.YES)
    return data


def test_action_is_done_logged_reported_and_undone_by_one_command(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    a = grow.act(data, CH, "title", "Дикі історії · {date}", "CTR 2% нижче медіани", chat, NOW)
    assert a.status == grow.DONE and a.old is None
    assert grow.settings(data, CH) == {"title": "Дикі історії · {date}"}
    assert [x.id for x in grow.Log(data).all()] == [a.id]
    report = chat.sent[-1][0]
    assert "Зробив сам" in report and f"producer undo {a.id}" in report
    assert chat.sent[-1][1] is None  # no buttons: it did not ask

    back = grow.undo(data, chat, NOW + timedelta(hours=1))
    assert back.id == a.id and back.status == grow.UNDONE
    assert grow.settings(data, CH) == {}
    assert "Відкотив" in chat.sent[-1][0]
    with pytest.raises(grow.GrowError, match="no action to undo"):
        grow.undo(data, chat, NOW)


def test_undo_puts_back_the_old_value_and_waits_for_later_changes(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    first = grow.act(data, CH, "schedule", "18:00", "evening views", chat, NOW)
    second = grow.act(data, CH, "schedule", "20:00", "later still", chat, NOW)
    assert second.old == "18:00"
    with pytest.raises(grow.GrowError, match="undo that first"):
        grow.undo(data, chat, NOW, first.id)
    grow.undo(data, chat, NOW, second.id)
    assert grow.settings(data, CH)["schedule"] == "18:00"
    grow.undo(data, chat, NOW, first.id)
    assert grow.settings(data, CH) == {}


def test_series_stop_is_a_named_setting(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    grow.act(data, CH, "series/night-hunt", "stop", "retention 20% under the channel", chat, NOW)
    assert grow.settings(data, CH) == {"series/night-hunt": "stop"}
    assert "серія «night-hunt»" in chat.sent[-1][0]


@pytest.mark.parametrize(
    ("channel", "field", "match"),
    [
        ("channel-unknown", "title", "not an own channel"),
        (CH, "price", "not a channel setting"),
        (CH, "series/Bad Name", "not a channel setting"),
    ],
)
def test_refused_actions_change_and_send_nothing(
    tmp_path: Path, channel: str, field: str, match: str
) -> None:
    data, chat = _data(tmp_path), FakeChat()
    with pytest.raises(grow.GrowError, match=match):
        grow.act(data, channel, field, "x", "why", chat, NOW)
    assert chat.sent == [] and grow.Log(data).all() == []


def test_his_projects_are_not_own_channels(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    with pytest.raises(grow.GrowError, match="not an own channel"):
        grow.act(data, "hivewood", "title", "x", "growth is not ours there (F9)", chat, NOW)


@pytest.mark.parametrize(("cost", "doubt"), [(5.0, False), (0.0, True)])
def test_cost_or_legal_doubt_waits_for_his_yes(tmp_path: Path, cost: float, doubt: bool) -> None:
    data, chat = _data(tmp_path), FakeChat()
    a = grow.act(data, CH, "cover", "new-style", "a paid cover tool", chat, NOW, cost, doubt)
    assert a.status == grow.WAITS
    assert grow.settings(data, CH) == {}  # not done
    text, buttons = chat.sent[-1]
    assert buttons == bot.buttons(a.id) and "Без твого «так» не роблю" in text

    assert grow.settle(data, chat, NOW) == []  # no answer yet: still waits
    with bot.Store(data).edit() as items:
        items[a.id].status = bot.YES
    settled = grow.settle(data, chat, NOW + timedelta(minutes=5))
    assert [s.status for s in settled] == [grow.DONE]
    assert grow.settings(data, CH) == {"cover": "new-style"}
    assert "Зробив сам" in chat.sent[-1][0]
    grow.undo(data, chat, NOW, a.id)
    assert grow.settings(data, CH) == {}


def test_no_or_silence_drops_the_waiting_action(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    a = grow.act(data, CH, "format", "long", "test long videos", chat, NOW, legal_doubt=True)
    bot.expire(chat, bot.Store(data), NOW + bot.OPEN_FOR)
    settled = grow.settle(data, chat, NOW + bot.OPEN_FOR)
    assert [s.id for s in settled] == [a.id] and settled[0].status == grow.REFUSED
    assert grow.settings(data, CH) == {}
    with pytest.raises(grow.GrowError, match="only a done action"):
        grow.undo(data, chat, NOW, a.id)


@pytest.mark.real_learning_month
def test_no_action_report_during_the_learning_month(tmp_path: Path) -> None:
    data, chat = _data(tmp_path), FakeChat()
    with pytest.raises(learning.LearningError):
        grow.act(data, CH, "title", "x", "why", chat, datetime(2026, 12, 10, tzinfo=UTC))
    assert chat.sent == [] and grow.settings(data, CH) == {}


def test_the_rules_file_lists_the_settings_of_f6() -> None:
    rules = grow.load_rules()
    assert {"title", "cover", "schedule", "format", "director-style", "series"} <= set(rules.fields)
    assert rules.free_up_to_eur == 0


def test_the_bot_does_a_waiting_action_right_after_his_yes(tmp_path: Path) -> None:
    """Nothing waits on him but the button: the bot's round settles the action itself."""
    data, chat = _data(tmp_path), FakeChat()
    a = grow.act(data, CH, "cover", "paid-style", "paid tool", chat, NOW, cost_eur=9)

    class OnePress:
        def __init__(self, stop: threading.Event) -> None:
            self.stop = stop

        def get_updates(
            self, offset: int | None = None, timeout: int = 25
        ) -> tuple[list[Update], int]:
            self.stop.set()
            press = Update(update_id=1, kind="button", callback_id="cb", data=f"p:{a.id}:y")
            return [press], 2

    stop = threading.Event()
    bot.serve(
        chat, OnePress(stop), data, stop, clock=lambda: NOW,
        after=lambda now: grow.settle(data, chat, now),
    )  # fmt: skip
    assert grow.settings(data, CH) == {"cover": "paid-style"}
    assert grow.Log(data).all()[0].status == grow.DONE
