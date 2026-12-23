"""T50: a neighbour's fallback reaches him the same day (fixtures only, no network)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from producer import cli, fallbacks

SAMPLE = Path(__file__).parent / "samples" / "journal" / "025.jsonl"
DAY = date(2026, 12, 23)


def _entries() -> list[dict[str, object]]:
    return [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines()]


class Chat:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send_message(self, text: str, buttons: object = None) -> int:
        self.sent.append(text)
        return len(self.sent)


def test_the_three_025_lines_give_one_event_naming_the_sound() -> None:
    events = fallbacks.scan(_entries())
    assert len(events) == 1
    event = events[0]
    assert (event.project, event.episode) == ("hivewood", "025-20261223")
    assert event.what == "звуки плану не наші"
    assert "тріск полум'я" in event.reason
    assert event.count == 3
    assert event.more == ["без музики", "фолбек рендеру"]


def test_the_message_names_025_and_the_sound() -> None:
    text = fallbacks.message(fallbacks.scan(_entries()), DAY)
    assert "2026-12-23" in text
    assert "hivewood 025-20261223" in text
    assert "тріск полум'я" in text
    assert "фолбек рендеру" in text
    assert text.count("•") == 1


def test_a_clean_day_gives_no_message() -> None:
    clean = [
        {"MESSAGE": "Telegram polling failed: getUpdates: Bad Gateway",
         "_SYSTEMD_USER_UNIT": "hivewood.service"},
        {"MESSAGE": "025-20261223: released", "_SYSTEMD_USER_UNIT": "hivewood.service"},
    ]  # fmt: skip
    assert fallbacks.scan(clean) == []
    assert fallbacks.message([], DAY) == ""
    chat = Chat()
    assert cli._fallbacks("2026-12-23", False, entries=clean, chat=chat) == 0
    assert chat.sent == []


def test_cli_sends_one_message() -> None:
    chat = Chat()
    assert cli._fallbacks("2026-12-23", False, entries=_entries(), chat=chat) == 0
    assert len(chat.sent) == 1
    assert "025-20261223" in chat.sent[0]


def test_other_units_are_not_ours() -> None:
    entries = [
        {"MESSAGE": "myobsidian-notebooklm-updater.service: Failed with result 'exit-code'.",
         "USER_UNIT": "myobsidian-notebooklm-updater.service",
         "_SYSTEMD_USER_UNIT": "init.scope"},
        {"MESSAGE": "x-1: assembly path failed, own render instead: boom",
         "_SYSTEMD_USER_UNIT": "someone-else.service"},
    ]  # fmt: skip
    assert fallbacks.scan(entries) == []


def test_a_failed_studio_unit_is_named() -> None:
    entries = [
        {"MESSAGE": "producer-weekly.service: Failed with result 'exit-code'.",
         "_SYSTEMD_USER_UNIT": "init.scope"},
    ]  # fmt: skip
    events = fallbacks.scan(entries)
    assert [(e.project, e.episode, e.what, e.reason) for e in events] == [
        ("producer", "producer-weekly.service", "юніт упав", "exit-code")
    ]


def test_a_sounds_stop_without_episode_joins_the_next_line() -> None:
    entries = [
        {"MESSAGE": "plan sounds with no id (not English words): 'тріск полум\\'я'",
         "_SYSTEMD_USER_UNIT": "hivewood.service"},
        {"MESSAGE": "026-20261224: assembly path failed, own render instead: sounds",
         "_SYSTEMD_USER_UNIT": "hivewood.service"},
    ]  # fmt: skip
    events = fallbacks.scan(entries)
    assert len(events) == 1
    assert events[0].episode == "026-20261224"
    assert events[0].what == "звуки плану без id"
