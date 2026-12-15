"""Channel proposals: the gate, the seven parts and the examples (criteria 4 and 5)."""

import copy
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from brain.claude import Claude, Job

from producer import config, gate, learning, propose, scan
from producer.bot import Store
from producer.findings import claude
from test_bot import FakeChat

NOW = datetime(2027, 1, 5, 9, 0, tzinfo=UTC)
SAMPLE = Path(__file__).parent / "samples" / "card.v1.json"
IDS = [f"UC{c * 22}" for c in "abcdef"]


class Answer:
    """A recorded model answer; the task it got is kept."""

    def __init__(self, **change: Any) -> None:
        self.answer: dict[str, Any] = {
            "slug": "how-things-work",
            "name": "Як це працює",
            "niche": "Короткі пояснення, як працюють речі довкола, англійською.",
            "examples": {"ids": IDS[:3], "note": "Питання на початку, відповідь у кінці."},
            "format": "Вертикальні 45 с; режисер планує, збірка рендерить, postpilot публікує.",
            "monetization": "Партнерська програма з рекламою: оцінка 4-6 місяців.",
            "legal": "Усе згенероване, з позначкою ШІ; музика лише з власних треків.",
            "risks": "Ніша тісна; беремо темп і точність.",
            "cost": "0 EUR на місяць; його час: 10 хвилин на тиждень.",
        }
        self.answer.update(change)
        self.tasks: list[str] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        assert job == propose.JOB
        self.tasks.append(task)
        return copy.deepcopy(self.answer)


def _cfg(tmp_path: Path, cards: int = 6) -> config.Config:
    data = tmp_path / "data"
    data.mkdir()
    cfg = config.parse(f'[data]\npath = "{data}"\n', repo_root=tmp_path / "repo")
    for i, cid in enumerate(IDS[:cards]):
        doc = json.loads(SAMPLE.read_text(encoding="utf-8"))
        doc["channel"].update(id=cid, title=f"Channel {i}")
        doc["numbers"]["views_per_day"]["value"] = 1000.0 * (i + 1)
        scan.write_card(cfg, doc)
    return cfg


def test_a_complete_page_is_sent_with_yes_no(tmp_path: Path) -> None:
    cfg, chat, model = _cfg(tmp_path), FakeChat(), Answer()
    result = propose.run(cfg, model, NOW, chat)
    assert result.sent and result.refused == []
    assert result.proposal_id == "channel-how-things-work"
    text, buttons = chat.sent[0]
    assert buttons is not None and buttons[0][0][0] == "так"
    assert "## Юридична перевірка" in text
    assert result.path is not None and result.path.read_text(encoding="utf-8") == text
    assert Store(cfg.data).all()["channel-how-things-work"].status == "open"


def test_example_numbers_come_from_the_cards(tmp_path: Path) -> None:
    result = propose.run(_cfg(tmp_path), Answer(), NOW, FakeChat())
    line = next(x for x in result.page.splitlines() if IDS[0] in x)
    assert "12 500 підписників" in line and "2 400 000 переглядів" in line
    assert line.endswith("youtube-data-api, 2026-12-03")


@pytest.mark.parametrize("part", ["niche", "format", "monetization", "legal", "risks", "cost"])
def test_a_page_missing_a_part_is_not_sent(tmp_path: Path, part: str) -> None:
    chat, model = FakeChat(), Answer()
    del model.answer[part]
    result = propose.run(_cfg(tmp_path), model, NOW, chat)
    assert not result.sent and chat.sent == []
    assert result.refused == [f"part missing or empty: {part}"]


def test_an_empty_part_is_not_sent(tmp_path: Path) -> None:
    chat = FakeChat()
    result = propose.run(_cfg(tmp_path), Answer(legal="   "), NOW, chat)
    assert chat.sent == [] and result.refused == ["part missing or empty: legal"]


@pytest.mark.parametrize(
    ("ids", "why"),
    [
        (IDS[:2], "examples name 2 card channel(s), need 3-5"),
        (IDS[:6], "examples name 6 card channel(s), need 3-5"),
        ([*IDS[:3], "UCinvented"], "examples name channels without a card: UCinvented"),
    ],
)
def test_examples_must_be_3_to_5_card_channels(tmp_path: Path, ids: list[str], why: str) -> None:
    chat = FakeChat()
    model = Answer(examples={"ids": ids, "note": "x"})
    result = propose.run(_cfg(tmp_path), model, NOW, chat)
    assert chat.sent == [] and why in result.refused


def test_a_page_longer_than_one_message_is_not_sent(tmp_path: Path) -> None:
    chat = FakeChat()
    model = Answer(**{k: "довгий текст " * 80 for k in ("niche", "format", "legal", "risks")})
    result = propose.run(_cfg(tmp_path), model, NOW, chat)
    assert chat.sent == [] and result.refused[0].startswith("page is ")


def test_a_closed_gate_refuses_before_the_model_and_says_why(tmp_path: Path) -> None:
    cfg, chat, model = _cfg(tmp_path), FakeChat(), Answer()
    path = cfg.data / gate.CHANNELS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"channels": [{"id": "channel-one"}]}), encoding="utf-8")
    result = propose.run(cfg, model, NOW, chat)
    assert result.refused == [
        "the gate is closed: channel-one is not monetized yet (no ad revenue)"
    ]
    assert model.tasks == [] and chat.sent == [] and result.path is None


def test_a_second_proposal_waits_for_the_first_answer(tmp_path: Path) -> None:
    cfg, chat = _cfg(tmp_path), FakeChat()
    assert propose.run(cfg, Answer(), NOW, chat).sent
    again = propose.run(cfg, Answer(slug="other"), NOW, chat)
    assert again.refused == [
        "the gate is closed: proposal channel-how-things-work waits for his answer"
    ]
    assert len(chat.sent) == 1


def test_too_few_cards_need_no_model(tmp_path: Path) -> None:
    model = Answer()
    result = propose.run(_cfg(tmp_path, cards=2), model, NOW, FakeChat())
    assert result.refused == ["only 2 market card(s), need at least 3"] and model.tasks == []


def test_a_dry_run_writes_the_page_and_sends_nothing(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    result = propose.run(cfg, Answer(), NOW)
    assert not result.sent and result.refused == []
    assert result.path == cfg.data / "proposals" / "2027-01-05-channel-how-things-work.md"
    assert Store(cfg.data).all() == {}


def test_the_learning_month_refuses_a_real_send(tmp_path: Path) -> None:
    chat = FakeChat()
    month = learning.Period(date(2027, 1, 1), date(2027, 2, 1))
    with pytest.raises(learning.LearningError, match="learning month"):
        propose.run(_cfg(tmp_path), Answer(), NOW, chat, month)
    assert chat.sent == []


def test_the_model_sees_the_fastest_cards_as_data(tmp_path: Path) -> None:
    model = Answer()
    propose.run(_cfg(tmp_path), model, NOW)
    task = model.tasks[0]
    assert task.startswith("Today: 2027-01-05") and task.index(IDS[5]) < task.index(IDS[0])


def test_prompt_and_schema_load() -> None:
    runner: Claude = claude()
    assert "Ukrainian" in runner.prompt(propose.JOB)
    schema = runner.schema(propose.JOB)
    assert schema["required"] == ["slug", "name"]  # the parts are checked by code, not schema


def test_the_model_sees_the_cards_that_earn_first_not_the_most_viewed() -> None:
    """T41: an Indian Shorts channel with 30x the views ranks below a US long-video one."""
    doc = json.loads(SAMPLE.read_text(encoding="utf-8"))
    cheap = copy.deepcopy(doc)
    cheap["channel"].update(id="UCcheap", country="IN")
    cheap.update(shows="Daily life tips", made="Vertical Shorts under a minute")
    cheap["numbers"]["views_per_day"]["value"] = 300_000.0
    paying = copy.deepcopy(doc)
    paying["channel"].update(id="UCpaying", country="US")
    paying.update(shows="Science explained", made="Long-form videos of twenty minutes")
    paying["numbers"]["views_per_day"]["value"] = 10_000.0
    assert [d["channel"]["id"] for d in propose.pick([cheap, paying])] == ["UCpaying", "UCcheap"]
    task = propose.task([paying], "2027-01-05")
    assert '"length": "long"' in task and '"usd_per_day_estimate": 200.0' in task
