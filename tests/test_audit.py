"""The audit of his projects (T19): numbers + public data + yt-audit -> one page."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from brain.claude import ClaudeError, Job

from curves import FIVE_SHAPES, stats_doc
from producer import audit, cli, config, learning, levers, numbers, weekly, youtube

NOW = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)
CHANNEL = "UCchannel000000000000000"
UPLOADS = "UUchannel000000000000000"
CONFIG = """
[data]
path = "{data}"

[[project]]
name = "{name}"
kind = "his"
stats = "{stats}"
"""
TITLES = [
    "Сусід ловить рибу в калюжі",
    "Кума прийшла по сіль а взяла сало",
    "Трактор лагодять звичайною ложкою",
    "Хто знає все про всіх на вулиці",
    "Суддя на лавці виносить вирок",
    "Будильник що знає одне слово",
    "Вареники летять аж на Місяць",
]
ANSWER = {
    "stands": "Канал молодий, перегляди рівні, утримання високе.",
    "lever": "hook",
    "why": "Медіана 120 переглядів при 90% перегляду: хто почав, той дивиться.",
    "this_week": "Попросити письменника коротший перший рядок, до 5 слів.",
    "works": ["Щоденний ритм о 18:00.", "Довжина до 30 секунд."],
    "not_yet": "Не міняти платформи: замало відео, щоб порівняти.",
}


def _item(index: int, video_id: str) -> dict[str, Any]:
    published = NOW - timedelta(days=index + 1)
    return {
        "id": video_id,
        "snippet": {
            "channelId": CHANNEL,
            "publishedAt": published.strftime("%Y-%m-%dT17:00:00Z"),
            "title": TITLES[index % len(TITLES)],
            "description": "Опис серії.",
            "tags": [],
        },
        "statistics": {"viewCount": str(100 + 10 * index), "likeCount": "4", "commentCount": "1"},
        "contentDetails": {"duration": "PT24S"},
    }


class FakeYouTube:
    """Answers the three calls the audit makes; counts every call."""

    def __init__(self, uploads: list[str]) -> None:
        self.uploads = uploads
        self.calls: list[str] = []
        self.order = {vid: i for i, vid in enumerate(uploads)}

    def __call__(self, endpoint: str, params: Mapping[str, str]) -> dict[str, Any]:
        self.calls.append(endpoint)
        if endpoint == "videos":
            ids = params["id"].split(",")
            return {"items": [_item(self.order.get(i, 0), i) for i in ids if i in self.order]}
        if endpoint == "channels":
            return {
                "items": [
                    {
                        "id": CHANNEL,
                        "statistics": {
                            "subscriberCount": "12",
                            "videoCount": str(len(self.uploads)),
                            "viewCount": "900",
                        },
                        "contentDetails": {"relatedPlaylists": {"uploads": UPLOADS}},
                    }
                ]
            }
        if endpoint == "playlistItems":
            assert params["playlistId"] == UPLOADS
            return {"items": [{"contentDetails": {"videoId": v}} for v in self.uploads]}
        raise AssertionError(endpoint)


class Recorded:
    def __init__(self, answer: dict[str, Any] | None = None) -> None:
        self.answer = answer or dict(ANSWER)
        self.tasks: list[str] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        assert job.name == "audit" and not job.tools
        self.tasks.append(task)
        return self.answer


class Chat:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send_message(self, text: str) -> int:
        self.sent.append(text)
        return len(self.sent)


def _setup(tmp_path: Path, name: str, exported: int) -> tuple[config.Config, Path]:
    data, stats = tmp_path / "data", tmp_path / "stats"
    data.mkdir()
    stats.mkdir()
    for video_id, shape in FIVE_SHAPES[:exported]:
        doc = stats_doc(shape, video_id, project=name)
        (stats / f"{video_id}.json").write_text(json.dumps(doc), encoding="utf-8")
    text = CONFIG.format(data=data, stats=stats, name=name)
    path = tmp_path / "projects.toml"
    path.write_text(text, encoding="utf-8")
    return config.parse(text, repo_root=tmp_path / "repo"), path


def _client(tmp_path: Path, fake: FakeYouTube) -> youtube.Client:
    return youtube.Client(tmp_path / "yt.sqlite", fake, "own", clock=lambda: NOW)


def _uploads(exported: int, more: int) -> list[str]:
    return [vid for vid, _ in FIVE_SHAPES[:exported]] + [f"new{i:08d}" for i in range(more)]


def test_an_audit_without_enough_videos_says_so_and_asks_no_model(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "beekeeper", exported=3)
    asker = Recorded()
    with _client(tmp_path, FakeYouTube(_uploads(3, 4))) as client:
        [page] = audit.run(cfg, levers.load(), client, asker, NOW)
    assert not page.enough and page.lever is None
    assert asker.tasks == []
    assert "Замало даних: 3 відео з числами, треба 5" in page.text
    assert "Канал спільний" in page.text  # his main channel: totals are not the project's


def test_a_shared_channel_reads_only_the_exported_videos(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "beekeeper", exported=3)
    fake = FakeYouTube(_uploads(3, 4))
    with _client(tmp_path, fake) as client:
        audit.run(cfg, levers.load(), client, Recorded(), NOW)
    assert "playlistItems" not in fake.calls


def test_an_own_channel_adds_its_uploads_and_names_one_lever(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "hivewood", exported=2)
    asker = Recorded()
    fake = FakeYouTube(_uploads(2, 4))
    with _client(tmp_path, fake) as client:
        [page] = audit.run(cfg, levers.load(), client, asker, NOW)
        spent = client.spent()
    assert page.enough and page.lever == "hook"
    assert "Головний важіль: hook" in page.text
    assert "Лише бриф для письменника" in page.text  # hook has words: true
    assert "Відео: 6 (з утриманням в експорті: 2)" in page.text
    assert fake.calls.count("playlistItems") == 1
    assert spent == 4  # videos, channels, playlistItems, videos: 1 unit each


def test_the_model_sees_no_title_text(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "hivewood", exported=2)
    asker = Recorded()
    with _client(tmp_path, FakeYouTube(_uploads(2, 4))) as client:
        audit.run(cfg, levers.load(), client, asker, NOW)
    [task] = asker.tasks
    for title in TITLES:
        assert title not in task
        assert not audit.leaks(task.split("## Reading guides")[0], [title])
    assert '"title_chars"' in task and '"id": "hook"' in task


def test_a_lever_off_the_map_is_refused(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "hivewood", exported=2)
    with (
        _client(tmp_path, FakeYouTube(_uploads(2, 4))) as client,
        pytest.raises(ClaudeError, match="not on hivewood's map"),
    ):
        audit.run(cfg, levers.load(), client, Recorded(ANSWER | {"lever": "voice"}), NOW)


def test_a_page_with_line_text_is_refused(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "hivewood", exported=2)
    quoting = ANSWER | {"this_week": f"Назвати як «{TITLES[2]}», це працює."}
    with (
        _client(tmp_path, FakeYouTube(_uploads(2, 4))) as client,
        pytest.raises(audit.AuditError, match="words of a title"),
    ):
        audit.run(cfg, levers.load(), client, Recorded(quoting), NOW)


def test_a_page_over_its_length_is_refused(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "hivewood", exported=2)
    rules = audit.Rules(min_videos=5, recent=10, max_chars=500)
    with (
        _client(tmp_path, FakeYouTube(_uploads(2, 4))) as client,
        pytest.raises(audit.AuditError, match="characters, max 500"),
    ):
        audit.run(cfg, levers.load(), client, Recorded(), NOW, rules=rules)


def test_leaks_finds_four_words_in_a_row_only() -> None:
    title = "Сусід Іван ловить рибу в калюжі"
    assert audit.leaks("Він писав: сусід іван ловить рибу!", [title])
    assert not audit.leaks("Сусід ловить рибу, Іван ні.", [title])
    assert audit.leaks("Ось «Нове слово».", ["Нове слово"])


def test_durations_are_read() -> None:
    assert audit.seconds("PT24S") == 24
    assert audit.seconds("PT1M5.5S") == 65.5
    assert audit.seconds("bad") == 0


def test_in_the_learning_month_the_page_goes_as_working() -> None:
    page = audit.Page("hivewood", "Hivewood: аудит\nВідео: 6", enough=True, lever="hook")
    month = learning.Period(date(2026, 12, 3), date(2027, 1, 3))
    text, kind = audit.message(page, date(2026, 12, 10), month)
    assert kind == "working" and text.startswith("Працюю, вчуся: день 8 з 31.")
    assert "Відео: 6" in text
    assert audit.message(page, date(2027, 1, 5), month) == (page.text, "report")


def _cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exported: int = 2
) -> tuple[config.Config, FakeYouTube]:
    cfg, path = _setup(tmp_path, "hivewood", exported)
    monkeypatch.setenv("PRODUCER_CONFIG", str(path))
    fake = FakeYouTube(_uploads(exported, 4))
    monkeypatch.setattr(youtube, "open_client", lambda cfg, purpose: _client(tmp_path, fake))
    monkeypatch.setattr(weekly, "commit_data", lambda *a, **k: None)
    return cfg, fake


def test_cli_dry_run_prints_and_keeps_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg, _ = _cli(tmp_path, monkeypatch)
    chat = Chat()
    assert cli._his_audit([], dry_run=True, asker=Recorded(), chat=chat) == 0
    assert "Головний важіль: hook" in capsys.readouterr().out
    assert chat.sent == [] and not (cfg.data / "records").exists()


def test_cli_keeps_the_page_and_sends_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg, _ = _cli(tmp_path, monkeypatch)
    chat = Chat()
    assert cli._his_audit(["hivewood"], dry_run=False, asker=Recorded(), chat=chat, now=NOW) == 0
    kept = cfg.data / "records" / "his" / "audit-2026-12-10-hivewood.md"
    assert kept.read_text(encoding="utf-8").startswith("Hivewood: аудит 2026-12-10")
    [sent] = chat.sent
    assert "Головний важіль: hook" in sent


def test_cli_unknown_project_is_a_config_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _cli(tmp_path, monkeypatch)
    assert cli._his_audit(["nope"], dry_run=True, asker=Recorded(), chat=Chat()) == 2


def test_numbers_are_read_before_the_audit(tmp_path: Path) -> None:
    cfg, _ = _setup(tmp_path, "hivewood", exported=2)
    with _client(tmp_path, FakeYouTube(_uploads(2, 4))) as client:
        audit.run(cfg, levers.load(), client, Recorded(), NOW)
    assert len(numbers.videos(cfg, "hivewood")) == 2
