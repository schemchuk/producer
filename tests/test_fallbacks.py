"""T50: a neighbour's fallback reaches him the same day (fixtures only, no network)."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

from producer import cli, fallbacks

SAMPLE = Path(__file__).parent / "samples" / "journal" / "025.jsonl"
DAY = date(2026, 12, 23)


def _entries() -> list[dict[str, object]]:
    return [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines()]


def _never(project: str, episode: str) -> datetime | None:
    return None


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
    assert cli._fallbacks("2026-12-23", False, entries=clean, chat=chat, rendered=_never) == 0
    assert chat.sent == []


def test_cli_sends_one_message() -> None:
    chat = Chat()
    assert cli._fallbacks("2026-12-23", False, entries=_entries(), chat=chat, rendered=_never) == 0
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


def _systemd(text: str, unit: str = "hivewood.service") -> dict[str, object]:
    return {"MESSAGE": text, "USER_UNIT": unit, "_SYSTEMD_USER_UNIT": "init.scope"}


def _failure(unit: str, status: int = 1) -> list[dict[str, object]]:
    exited = f"{unit}: Main process exited, code=exited, status={status}/FAILURE"
    return [_systemd(exited, unit), _systemd(f"{unit}: Failed with result 'exit-code'.", unit)]


def _retry(unit: str) -> dict[str, object]:
    return _systemd(f"{unit}: Scheduled restart job, restart counter is at 1.", unit)


CHANGED: dict[str, object] = {"MESSAGE": "code changed, exiting for systemd to restart the bot",
           "_SYSTEMD_USER_UNIT": "hivewood.service"}  # fmt: skip
NEEDED = "Від тебе: відкрий вікно продюсера"


def test_a_planned_restart_is_not_counted() -> None:
    entries = [CHANGED, *_failure("hivewood.service", status=3)]
    assert fallbacks.scan(entries) == []


def test_status_3_alone_or_code_changed_with_another_status_is_a_failure() -> None:
    assert len(fallbacks.scan(_failure("hivewood.service", status=3))) == 1
    assert len(fallbacks.scan([CHANGED, *_failure("hivewood.service")])) == 1


def test_one_planned_restart_does_not_excuse_the_next_failure() -> None:
    entries = [CHANGED, *_failure("hivewood.service", 3), *_failure("hivewood.service", 3)]
    assert [event.count for event in fallbacks.scan(entries)] == [1]


def test_a_unit_that_finished_later_is_left_out() -> None:
    unit = "producer-eleven.service"
    ran = _systemd(f"Finished {unit} - Producer ElevenLabs counter.", unit)
    assert fallbacks.scan([*_failure(unit) * 4, ran]) == []
    assert len(fallbacks.scan([ran, *_failure(unit)])) == 1


def test_a_bot_started_again_is_left_out_but_a_crash_loop_is_not() -> None:
    unit = "hivewood.service"
    started = _systemd(f"Started {unit} - Hivewood Telegram approval bot.")
    assert fallbacks.scan([*_failure(unit), _retry(unit), started]) == []
    loop = [*_failure(unit), _retry(unit), started] * fallbacks.REPEATED
    events = fallbacks.scan(loop)
    assert [event.count for event in events] == [fallbacks.REPEATED]
    assert not events[0].retrying


def test_nothing_is_needed_while_a_unit_still_retries() -> None:
    unit = "producer-his-comments.service"
    events = fallbacks.scan([*_failure(unit), _retry(unit)])
    assert fallbacks.message(events, DAY).startswith("Від тебе нічого")


def test_he_is_needed_once_retries_repeat_or_stop() -> None:
    unit = "producer-his-comments.service"
    repeated = [*_failure(unit), _retry(unit)] * fallbacks.REPEATED
    stopped = [*_failure(unit), _retry(unit),
               _systemd(f"{unit}: Start request repeated too quickly.", unit)]  # fmt: skip
    for entries in (repeated, stopped, _failure(unit)):
        assert fallbacks.message(fallbacks.scan(entries), DAY).startswith(NEEDED)


def test_the_report_does_not_list_its_own_unit() -> None:
    assert fallbacks.scan(_failure(fallbacks.OWN_UNIT)) == []


def _line(text: str, minute: int) -> dict[str, object]:
    stamp = int(datetime(2026, 12, 25, 10, minute).timestamp() * 1_000_000)
    return {"MESSAGE": text, "_SYSTEMD_USER_UNIT": "hivewood.service",
            "__REALTIME_TIMESTAMP": str(stamp)}  # fmt: skip


def test_a_reel_rendered_after_its_fallback_is_left_out(tmp_path: Path) -> None:
    fallback = _line("027-20261225: assembly path failed, own render instead: sounds", 14)
    rendered = fallbacks.rendered_in({"hivewood": tmp_path})
    assert len(fallbacks.scan([fallback], rendered)) == 1  # no record

    record = tmp_path / "out" / "027-20261225" / "video.mp4.render.json"
    record.parent.mkdir(parents=True)
    record.write_text("{}", encoding="utf-8")
    at = datetime(2026, 12, 25, 11, 44).timestamp()
    os.utime(record, (at, at))
    assert fallbacks.scan([fallback], rendered) == []

    later = _line("027-20261225: assembly path failed, own render instead: again", 59)
    later["__REALTIME_TIMESTAMP"] = str(int((at + 60) * 1_000_000))
    assert len(fallbacks.scan([fallback, later], rendered)) == 1  # record is older

    no_music = _line("027-20261225: music bed not made (boom): no music", 20)
    assert len(fallbacks.scan([fallback, no_music], rendered)) == 1
