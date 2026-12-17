from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from producer import bot, learning
from test_bot import FakeChat

MONTH = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
INSIDE = datetime(2026, 12, 7, 9, 30, tzinfo=UTC)
AFTER = datetime(2027, 1, 3, 9, 30, tzinfo=UTC)


@pytest.mark.real_learning_month
def test_the_real_month_is_at_least_one_calendar_month() -> None:
    period = learning.load()
    assert period.end >= learning.add_month(period.start)
    assert period.start == date(2026, 12, 3)


@pytest.mark.parametrize(
    ("start", "end"),
    [(date(2026, 12, 3), date(2027, 1, 2)), (date(2027, 1, 31), date(2027, 2, 27))],
)
def test_a_shorter_month_fails(start: date, end: date) -> None:
    with pytest.raises(learning.LearningError, match="at least one calendar month"):
        learning.Period(start, end)


def test_a_month_ends_on_the_last_day_when_the_next_is_shorter() -> None:
    assert learning.add_month(date(2027, 1, 31)) == date(2027, 2, 28)
    assert learning.Period(date(2027, 1, 31), date(2027, 2, 28)).days == 28


@pytest.mark.real_learning_month
def test_the_file_needs_dates(tmp_path: Path) -> None:
    bad = tmp_path / "learning.yaml"
    bad.write_text("start: soon\nend: later\n", encoding="utf-8")
    with pytest.raises(learning.LearningError, match="must be dates"):
        learning.load(bad)


@pytest.mark.parametrize("kind", ["report", "proposal"])
def test_in_learning_mode_any_other_message_is_refused(kind: learning.Kind) -> None:
    chat = FakeChat()
    with pytest.raises(learning.LearningError, match="only 'working' and 'request'"):
        bot.send_report(chat, "Звіт", kind, INSIDE, MONTH)
    assert chat.sent == []


@pytest.mark.parametrize("kind", ["working", "request"])
def test_working_and_requests_go_out_in_the_month(kind: learning.Kind) -> None:
    chat = FakeChat()
    bot.send_report(chat, "Працюю.", kind, INSIDE, MONTH)
    assert chat.sent == [("Працюю.", None)]


def test_a_proposal_is_refused_in_the_month_and_nothing_is_stored(tmp_path: Path) -> None:
    chat, store = FakeChat(), bot.Store(tmp_path)
    with pytest.raises(learning.LearningError):
        bot.send_proposal(chat, store, "first-channel", "Відкрити канал?", INSIDE, MONTH)
    assert chat.sent == [] and store.all() == {}


def test_after_the_month_reports_and_proposals_go_out(tmp_path: Path) -> None:
    chat = FakeChat()
    bot.send_report(chat, "Звіт", "report", AFTER, MONTH)
    bot.send_proposal(chat, bot.Store(tmp_path), "a", "Пропозиція", AFTER, MONTH)
    assert [text for text, _ in chat.sent] == ["Звіт", "Пропозиція"]


def test_an_unknown_kind_is_refused() -> None:
    with pytest.raises(learning.LearningError, match="unknown"):
        learning.allow("news", INSIDE.date(), MONTH)  # type: ignore[arg-type]


def test_the_working_message_names_the_day() -> None:
    text = learning.working(MONTH, INSIDE.date(), ["Ринок: карток 27."])
    assert text == "Працюю, вчуся: день 5 з 31.\nРинок: карток 27."


def test_help_in_the_month_says_what_he_will_get() -> None:
    text = bot.help_text(INSIDE, MONTH)
    assert text.startswith(bot.HELP)
    assert "до 03.01.2027" in text
    assert bot.help_text(AFTER, MONTH) == bot.HELP


def test_his_word_closes_the_month_early(tmp_path: Path) -> None:
    period = learning.Period(date(2026, 12, 3), date(2027, 1, 3), closed=date(2026, 12, 17))
    assert period.active(date(2026, 12, 16))
    assert not period.active(date(2026, 12, 17))


@pytest.mark.real_learning_month
def test_closing_needs_his_word(tmp_path: Path) -> None:
    bad = tmp_path / "learning.yaml"
    bad.write_text("start: 2026-12-03\nend: 2027-01-03\nclosed: 2026-12-17\n", encoding="utf-8")
    with pytest.raises(learning.LearningError, match="closed_by"):
        learning.load(bad)
