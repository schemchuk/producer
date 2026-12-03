import io
import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from producer import youtube
from producer.cli import main

SAMPLES = Path(__file__).parent / "samples" / "youtube"
A = "UCaaaaaaaaaaaaaaaaaaaaaa"
B = "UCbbbbbbbbbbbbbbbbbbbbbb"


def _sample(name: str) -> dict[str, Any]:
    body: dict[str, Any] = json.loads((SAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    return body


class Recorded:
    """Answers from the recorded samples; keeps every call it was asked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, str]]] = []

    def __call__(self, endpoint: str, params: Mapping[str, str]) -> dict[str, Any]:
        self.calls.append((endpoint, dict(params)))
        body = _sample(endpoint)
        if "id" in params:
            ids = params["id"].split(",")
            body["items"] = [item for item in body["items"] if item["id"] in ids]
        return body


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def _client(
    tmp_path: Path, purpose: youtube.Purpose = "scan"
) -> tuple[youtube.Client, Recorded, Clock]:
    fetch, clock = Recorded(), Clock()
    client = youtube.Client(tmp_path / "youtube.sqlite", fetch, purpose, clock=clock)
    return client, fetch, clock


def test_recorded_channels_answer_is_read_by_id(tmp_path: Path) -> None:
    client, fetch, _ = _client(tmp_path)
    with client:
        got = client.channels([A, B])
        assert got[A]["statistics"]["subscriberCount"] == "41000"
        assert set(got) == {A, B}
        assert len(fetch.calls) == 1
        assert fetch.calls[0][1]["id"] == f"{A},{B}"
        assert client.spent() == 1


def test_cached_channel_costs_zero_units(tmp_path: Path) -> None:
    client, fetch, clock = _client(tmp_path)
    with client:
        client.channels([A])
        clock.now += timedelta(hours=1)
        assert client.channels([A])[A]["id"] == A
        assert client.spent() == 1
        clock.now += timedelta(days=6)
        assert client.channels([A])[A]["id"] == A
        assert client.spent() == 0
        assert len(fetch.calls) == 1


def test_channel_is_fetched_again_after_its_window(tmp_path: Path) -> None:
    client, fetch, clock = _client(tmp_path)
    with client:
        client.channels([A])
        clock.now += timedelta(days=7)
        client.channels([A, B])
        assert [c[1]["id"] for c in fetch.calls] == [A, f"{A},{B}"]


def test_only_stale_ids_are_fetched(tmp_path: Path) -> None:
    client, fetch, _ = _client(tmp_path)
    with client:
        client.channels([A])
        client.channels([A, B])
        assert [c[1]["id"] for c in fetch.calls] == [A, B]


def test_missing_id_is_cached_as_missing(tmp_path: Path) -> None:
    client, fetch, _ = _client(tmp_path)
    gone = "UCgonegonegonegonegonegon"
    with client:
        assert client.channels([gone]) == {}
        assert client.channels([gone]) == {}
        assert len(fetch.calls) == 1


def test_ids_go_fifty_per_call(tmp_path: Path) -> None:
    client, fetch, _ = _client(tmp_path)
    with client:
        client.videos(f"v{i:03d}" for i in range(120))
        assert [len(c[1]["id"].split(",")) for c in fetch.calls] == [50, 50, 20]
        assert client.spent() == 3


def test_search_is_cached_by_query(tmp_path: Path) -> None:
    client, fetch, _ = _client(tmp_path)
    with client:
        items = client.search("bees", type="channel")
        assert [i["id"]["channelId"] for i in items] == [A, B]
        client.search("bees", type="channel")
        client.search("honey", type="channel")
        assert [c[1]["q"] for c in fetch.calls] == ["bees", "honey"]
        assert client.spent() == 200


def test_budget_stops_the_scan_before_its_limit(tmp_path: Path) -> None:
    client, fetch, _ = _client(tmp_path)
    with client:
        for i in range(80):
            client.search(f"query {i}")
        assert client.spent() == youtube.SCAN_UNITS
        with pytest.raises(youtube.BudgetError, match="0 left today for scan"):
            client.search("one more")
        assert len(fetch.calls) == 80
        with pytest.raises(youtube.BudgetError):  # 1 unit is over the scan limit too
            client.channels([A])
        assert len(fetch.calls) == 80


def test_own_channels_keep_their_two_thousand(tmp_path: Path) -> None:
    scan, _, clock = _client(tmp_path)
    with scan:
        for i in range(80):
            scan.search(f"query {i}")
    own = youtube.Client(tmp_path / "youtube.sqlite", Recorded(), "own", clock=clock)
    with own:
        assert own.left() == 2_000
        own.channels([A])
        assert own.left() == 1_999
        assert own.spent("own") == 1


def test_budget_resets_on_the_next_pacific_day(tmp_path: Path) -> None:
    client, _, clock = _client(tmp_path)
    clock.now = datetime(2026, 12, 3, 7, 59, tzinfo=UTC)  # 23:59 in California
    with client:
        client.search("bees")
        assert client.spent() == 100
        clock.now = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)  # midnight there
        assert client.spent() == 0
        assert client.left() == youtube.SCAN_UNITS


def test_load_key_from_env_then_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text('YOUTUBE_API_KEY="from-file"\n', encoding="utf-8")
    assert youtube.load_key(env_file, {}) == "from-file"
    assert youtube.load_key(env_file, {"YOUTUBE_API_KEY": "from-env"}) == "from-env"
    with pytest.raises(youtube.YouTubeError, match="YOUTUBE_API_KEY is not set"):
        youtube.load_key(tmp_path / "none", {})


def test_http_error_never_shows_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(url: str, timeout: float) -> None:
        body = io.BytesIO(b'{"error": {"errors": [{"reason": "quotaExceeded"}]}}')
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, body)  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    with pytest.raises(youtube.YouTubeError) as error:
        youtube.http_fetch("secret-key")("channels", {"id": A})
    assert str(error.value) == "channels: HTTP 403 quotaExceeded"
    assert "secret-key" not in repr(error.value.__cause__) + repr(error.value.__context__)


def test_quota_command_shows_today(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    conf = tmp_path / "projects.toml"
    conf.write_text(f'[data]\npath = "{tmp_path / "data"}"\n', encoding="utf-8")
    monkeypatch.setenv("PRODUCER_CONFIG", str(conf))
    assert main(["quota"]) == 0
    out = capsys.readouterr().out
    assert "spent 0 of 10000" in out
    assert "scan 0 of 8000" in out
