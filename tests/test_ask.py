"""T44: whenever the producer needs him, it asks one clear question with the answers that work."""

from datetime import timedelta
from pathlib import Path

import pytest

from producer import bot, learning
from test_bot import NOW, FakeChat, _press

Q = "Канал «Плітківці»: назва відео задовга для YouTube.\nЯку назву ставимо?"


@pytest.fixture
def store(tmp_path: Path) -> bot.Store:
    return bot.Store(tmp_path)


def test_a_question_goes_out_with_its_answers_as_buttons(store: bot.Store) -> None:
    chat = FakeChat()
    bot.ask(chat, store, "title-014", Q, ["Коротка", "Як була"], NOW, silence="Як була")
    [(text, buttons)] = chat.sent
    assert text.startswith(Q) and bot.FREE_WORDS in text and "«Як була»" in text
    assert buttons == [[("Коротка", "p:title-014:0")], [("Як була", "p:title-014:1")]]
    assert store.all()["title-014"].options == ["Коротка", "Як була"]


def test_his_button_is_his_answer(store: bot.Store) -> None:
    chat = FakeChat()
    bot.ask(chat, store, "title-014", Q, ["Коротка", "Як була"], NOW)
    bot.handle(chat, store, _press("p:title-014:0"), NOW)
    asked = store.all()["title-014"]
    assert (asked.status, asked.how) == ("Коротка", "button")
    assert chat.answered == ["Записав: Коротка."]
    assert chat.edited[101].endswith("Твоя відповідь: Коротка.")


def test_a_button_past_the_answers_or_a_yes_on_a_question_is_unknown(store: bot.Store) -> None:
    chat = FakeChat()
    bot.ask(chat, store, "q", Q, ["А", "Б"], NOW)
    bot.handle(chat, store, _press("p:q:7"), NOW)
    bot.handle(chat, store, _press("p:q:y", 2), NOW)
    assert chat.answered == ["Не знаю такої кнопки."] * 2
    assert store.all()["q"].status == "open"


def test_silence_means_what_the_question_said_or_no_answer(store: bot.Store) -> None:
    chat = FakeChat()
    bot.ask(chat, store, "a", Q, ["А", "Б"], NOW, silence="Б")
    bot.ask(chat, store, "b", Q, ["А", "Б"], NOW)
    bot.expire(chat, store, NOW + timedelta(days=7))
    items = store.all()
    assert (items["a"].status, items["b"].status) == ("Б", bot.NO_ANSWER)
    assert chat.edited[101].endswith("Минуло 7 днів без відповіді: Б.")


def test_a_proposal_still_means_no_on_silence(store: bot.Store) -> None:
    chat = FakeChat()
    bot.send_proposal(chat, store, "p", "Відкрити?", NOW)
    bot.expire(chat, store, NOW + timedelta(days=7))
    assert store.all()["p"].status == bot.NO


@pytest.mark.parametrize(
    ("question", "options", "silence", "why"),
    [
        ("Що робимо далі.", ["А", "Б"], None, "ending with '\\?'"),
        ("Що робимо?\nДай знати.", ["А", "Б"], None, "ending with '\\?'"),
        (Q, ["А"], None, "2-4 answers"),
        (Q, ["А", "Б", "В", "Г", "Д"], None, "2-4 answers"),
        (Q, ["А", "а"], None, "must differ"),
        (Q, ["А", "x" * 41], None, "1-40 characters"),
        (Q, ["А", "Б"], "В", "silence must mean"),
    ],
)
def test_a_vague_question_is_refused_before_it_is_sent(
    store: bot.Store, question: str, options: list[str], silence: str | None, why: str
) -> None:
    chat = FakeChat()
    with pytest.raises(ValueError, match=why):
        bot.ask(chat, store, "q", question, options, NOW, silence)
    assert chat.sent == [] and store.all() == {}


def test_a_question_passes_in_the_learning_month(store: bot.Store) -> None:
    period = learning.Period(NOW.date(), learning.add_month(NOW.date()))
    chat = FakeChat()
    bot.ask(chat, store, "q", Q, ["А", "Б"], NOW, period=period)
    assert len(chat.sent) == 1


def test_an_old_proposals_file_still_reads(store: bot.Store) -> None:
    store.path.parent.mkdir(parents=True)
    store.path.write_text(
        '{"proposals": [{"id": "x", "text": "t", "message_id": 1, '
        '"sent_at": "2026-12-01T00:00:00Z", "status": "так"}]}',
        "utf-8",
    )
    assert store.all()["x"].options is None
