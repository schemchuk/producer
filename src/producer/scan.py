"""The daily market scan and its cards (T11, spec F1, ADR 003, ADR 009).

Today's slice of `knowledge/market/queries.yaml` -> `search.list` for videos of the rule's
window -> the channels behind them -> the "fast from zero" rule (code, `producer.market`)
-> `cards/<channel id>.yaml` in the data clone, each checked against `card/v1`. The rule
decides which channels get a card; `claude -p` only writes a new card's words. A card that
exists keeps its words and the day it was found; its numbers are read again.
"""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from brain.claude import ClaudeError, Job

from producer import contracts, freellm, market
from producer.config import REPO_ROOT, Config
from producer.findings import Asker
from producer.youtube import BudgetError, Client

QUERIES = REPO_ROOT / "knowledge" / "market" / "queries.yaml"
FOLDER = Path("cards")
LOG = Path("records") / "scan-log.json"
SOURCE = "youtube-data-api"
JOB = Job("card", timeout=10 * 60)
WORDS = ("shows", "made", "tools", "why")
VIDEOS_PER_CHANNEL = 5
CARDS_PER_ASK = 10
_LANGUAGE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]+)*$")
_COUNTRY = re.compile(r"^[A-Z]{2}$")


class QueriesError(Exception):
    """The queries file is wrong."""


@dataclass(frozen=True)
class Query:
    q: str
    language: str


@dataclass
class Report:
    queries: list[str] = field(default_factory=list)
    checked: int = 0
    new: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    stopped: str | None = None
    yields: list[dict[str, Any]] = field(default_factory=list)  # per query, for `learn`


def load_queries(path: Path = QUERIES) -> list[Query]:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise QueriesError(f"{path}: cannot read: {error}") from error
    items = doc.get("queries") if isinstance(doc, dict) else None
    if not isinstance(items, list) or not items:
        raise QueriesError(f"{path}: needs a non-empty 'queries' list")
    queries = []
    for i, item in enumerate(items):
        q = item.get("q") if isinstance(item, dict) else None
        language = item.get("language") if isinstance(item, dict) else None
        if not isinstance(q, str) or not q.strip():
            raise QueriesError(f"{path}: query {i} needs a 'q'")
        if not isinstance(language, str) or not _LANGUAGE.match(language):
            raise QueriesError(f"{path}: query {i} needs a BCP 47 'language'")
        queries.append(Query(q=q.strip(), language=language))
    if len({q.q for q in queries}) != len(queries):
        raise QueriesError(f"{path}: a query is listed twice")
    return queries


def todays_slice(queries: list[Query], day: date) -> list[Query]:
    """Query number i runs on weekday i % 7, so the whole list runs once a week."""
    return [q for i, q in enumerate(queries) if i % 7 == day.weekday()]


# cards on disk: YAML read without turning dates into objects, so a card reads back as written


class _Loader(yaml.SafeLoader):
    pass


_Loader.yaml_implicit_resolvers = {
    key: [r for r in resolvers if r[0] != "tag:yaml.org,2002:timestamp"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def card_path(cfg: Config, channel_id: str) -> Path:
    return cfg.data / FOLDER / f"{channel_id}.yaml"


def load_card(path: Path) -> dict[str, Any]:
    doc = yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader)  # noqa: S506
    contracts.validate(doc, "card")
    card: dict[str, Any] = doc
    return card


def cards(cfg: Config) -> list[dict[str, Any]]:
    folder = cfg.data / FOLDER
    return [load_card(p) for p in sorted(folder.glob("*.yaml"))] if folder.is_dir() else []


def write_card(cfg: Config, doc: dict[str, Any]) -> Path:
    contracts.validate(doc, "card")
    path = card_path(cfg, doc["channel"]["id"])
    path.parent.mkdir(exist_ok=True)
    text = yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100)
    path.write_text(text, encoding="utf-8")
    return path


# from the API's answers to a card


def _int(value: Any) -> int:
    return int(value) if isinstance(value, (int, str)) and str(value).isdigit() else 0


def _channel(item: dict[str, Any]) -> market.Channel:
    stats = item.get("statistics", {})
    hidden = stats.get("hiddenSubscriberCount") or "subscriberCount" not in stats
    return market.Channel(
        created=date.fromisoformat(item["snippet"]["publishedAt"][:10]),
        subscribers=None if hidden else _int(stats["subscriberCount"]),
        views=_int(stats.get("viewCount")),
    )


def _fact(value: Any, read_at: str) -> dict[str, Any]:
    return {"value": value, "source": SOURCE, "read_at": read_at}


def card(
    item: dict[str, Any],
    passed: market.Pass,
    found: str,
    words: dict[str, Any],
    read_at: str,
) -> dict[str, Any]:
    snippet, stats = item["snippet"], item.get("statistics", {})
    seen = _channel(item)
    channel: dict[str, Any] = {"id": item["id"], "title": snippet.get("title") or item["id"]}
    language = snippet.get("defaultLanguage")
    if isinstance(language, str) and _LANGUAGE.match(language):
        channel["language"] = language
    country = snippet.get("country")
    if isinstance(country, str) and _COUNTRY.match(country):
        channel["country"] = country
    channel["created"] = _fact(seen.created.isoformat(), read_at)
    days = max(passed.age_days, 1)
    numbers: dict[str, Any] = {}
    if seen.subscribers is not None:
        numbers["subscribers"] = _fact(seen.subscribers, read_at)
    numbers["views"] = _fact(seen.views, read_at)
    numbers["videos"] = _fact(_int(stats.get("videoCount")), read_at)
    if seen.subscribers is not None:
        numbers["subscribers_per_day"] = _fact(round(seen.subscribers / days, 1), read_at)
    numbers["views_per_day"] = _fact(round(seen.views / days, 1), read_at)
    return {
        "contract": "card/v1",
        "channel": channel,
        "found": found,
        "numbers": numbers,
        "rule": {"id": passed.rule, "met": list(passed.met), "age_days": passed.age_days},
        **{key: words[key] for key in WORDS},
    }


# the model writes the words of new cards


def _video(item: dict[str, Any]) -> dict[str, Any]:
    snippet = item.get("snippet", {})
    return {
        "title": snippet.get("title", ""),
        "description": (snippet.get("description") or "")[:300],
        "tags": (snippet.get("tags") or [])[:10],
        "duration": item.get("contentDetails", {}).get("duration", ""),
        "views": _int(item.get("statistics", {}).get("viewCount")),
        "published": (snippet.get("publishedAt") or "")[:10],
    }


def task(channels: list[dict[str, Any]], videos: dict[str, list[dict[str, Any]]]) -> str:
    items = [
        {
            "id": item["id"],
            "title": item["snippet"].get("title", ""),
            "description": (item["snippet"].get("description") or "")[:600],
            "country": item["snippet"].get("country", ""),
            "created": item["snippet"]["publishedAt"][:10],
            "videos": [_video(v) for v in videos.get(item["id"], [])],
        }
        for item in channels
    ]
    return f"## Channels\n\n```json\n{json.dumps(items, indent=2, ensure_ascii=False)}\n```\n"


def _check(ids: set[str], words: dict[str, dict[str, Any]]) -> Callable[[dict[str, Any]], None]:
    """The card job's own rule: every channel of the group answered once, no other id."""

    def check(answer: dict[str, Any]) -> None:
        got: dict[str, dict[str, Any]] = {}
        for item in answer["cards"]:
            if item["id"] not in ids:
                raise ClaudeError(f"card: unknown channel id {item['id']!r}")
            if item["id"] in got:
                raise ClaudeError(f"card: channel {item['id']!r} answered twice")
            got[item["id"]] = {
                "shows": " ".join(item["shows"].split()),
                "made": " ".join(item["made"].split()),
                "tools": list(dict.fromkeys(t.strip() for t in item["tools"] if t.strip())),
                "why": " ".join(item["why"].split()),
            }
        missing = sorted(ids - got.keys())
        if missing:
            raise ClaudeError(f"card: no answer for {', '.join(missing)}")
        words.update(got)

    return check


def describe(
    asker: Asker, channels: list[dict[str, Any]], videos: dict[str, list[dict[str, Any]]]
) -> dict[str, dict[str, Any]]:
    """The words of each channel's card, asked in groups; every channel must be answered.

    With the producer's `freellm.Writer` a group goes to a free model first and falls back to
    `claude -p` when the answer breaks the schema or this rule (ADR 012).
    """
    words: dict[str, dict[str, Any]] = {}
    for start in range(0, len(channels), CARDS_PER_ASK):
        group = channels[start : start + CARDS_PER_ASK]
        check = _check({item["id"] for item in group}, words)
        if isinstance(asker, freellm.Writer):
            asker.ask(JOB, task(group, videos), check)
        else:
            check(asker.ask(JOB, task(group, videos)))
    return words


# the run


def _search(
    client: Client,
    todays: list[Query],
    after: str,
    report: Report,
    found: dict[str, list[str]],
    by_query: dict[str, set[str]],
) -> None:
    """Fill `found`: channel id -> its video ids, in the order found; kept if the budget stops.

    `by_query` gets the channels each query brought, for the yield log the lessons read.
    """
    for query in todays:
        items = client.search(
            query.q,
            type="video",
            order="viewCount",
            publishedAfter=after,
            relevanceLanguage=query.language,
        )
        report.queries.append(query.q)
        mine = by_query.setdefault(query.q, set())
        for item in items:
            channel_id = item.get("snippet", {}).get("channelId")
            video_id = item.get("id", {}).get("videoId")
            if channel_id:
                mine.add(channel_id)
                found.setdefault(channel_id, [])
                if video_id and video_id not in found[channel_id]:
                    found[channel_id].append(video_id)


def _videos(client: Client, ids: Iterable[str]) -> dict[str, dict[str, Any]]:
    try:
        return client.videos(ids)
    except BudgetError:
        return {}  # the words are written from the channel alone


def run(
    cfg: Config,
    client: Client,
    asker: Asker,
    now: datetime | None = None,
    queries: list[Query] | None = None,
    rule: market.FastRule | None = None,
) -> Report:
    now = now or datetime.now(UTC)
    rule = rule or market.load_rule()
    today, read_at = now.date(), now.strftime("%Y-%m-%dT%H:%M:%SZ")
    after = (now - timedelta(days=rule.younger_than_days)).strftime("%Y-%m-%dT00:00:00Z")
    report = Report()
    found: dict[str, list[str]] = {}
    by_query: dict[str, set[str]] = {}
    try:
        todays = todays_slice(queries or load_queries(), client.day())
        _search(client, todays, after, report, found, by_query)
    except BudgetError as error:
        report.stopped = str(error)
    try:
        channels = client.channels(found)
    except BudgetError as error:
        report.stopped = report.stopped or str(error)
        return report
    report.checked = len(channels)
    kept: dict[str, tuple[dict[str, Any], market.Pass]] = {}
    for channel_id, item in channels.items():
        passed = market.fast_from_zero(_channel(item), today, rule)
        if passed is not None:
            kept[channel_id] = (item, passed)
    old = {cid: load_card(p) for cid in kept if (p := card_path(cfg, cid)).exists()}
    fresh = [item for cid, (item, _) in kept.items() if cid not in old]
    words: dict[str, dict[str, Any]] = {}
    if fresh:
        wanted = [v for item in fresh for v in found[item["id"]][:VIDEOS_PER_CHANNEL]]
        fetched = _videos(client, wanted)
        videos = {
            item["id"]: [fetched[v] for v in found[item["id"]] if v in fetched] for item in fresh
        }
        words = describe(asker, fresh, videos)
    for channel_id, (item, passed) in kept.items():
        prior = old.get(channel_id)
        text = {key: prior[key] for key in WORDS} if prior else words[channel_id]
        write_card(
            cfg, card(item, passed, prior["found"] if prior else today.isoformat(), text, read_at)
        )
        (report.updated if prior else report.new).append(channel_id)
    report.yields = [
        {
            "q": q,
            "channels": len(ids),
            "kept": len(ids & kept.keys()),
            "new": len(ids & set(report.new)),
        }
        for q, ids in by_query.items()
    ]
    log_yields(cfg, today, report.yields)
    return report


def log_yields(cfg: Config, day: date, yields: list[dict[str, Any]]) -> None:
    """Append the day's yield per query to `records/scan-log.json` (read by `learn`)."""
    if not yields:
        return
    path = cfg.data / LOG
    doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": []}
    doc["runs"].append({"day": day.isoformat(), "queries": yields})
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_yields(cfg: Config) -> list[dict[str, Any]]:
    path = cfg.data / LOG
    if not path.exists():
        return []
    runs: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["runs"]
    return runs


# statistics over all cards


@dataclass(frozen=True)
class Summary:
    cards: int
    new_this_week: int
    languages: list[tuple[str, int]]
    met: list[tuple[str, int]]
    tools: list[tuple[str, int]]
    median_views_per_day: float | None
    median_subscribers_per_day: float | None


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 1) if values else None


def summary(docs: list[dict[str, Any]], today: date) -> Summary:
    week = (today - timedelta(days=7)).isoformat()
    numbers = [d["numbers"] for d in docs]
    return Summary(
        cards=len(docs),
        new_this_week=sum(d["found"] > week for d in docs),
        languages=Counter(d["channel"].get("language", "?") for d in docs).most_common(),
        met=Counter(m for d in docs for m in d["rule"]["met"]).most_common(),
        tools=Counter(t for d in docs for t in d["tools"]).most_common(10),
        median_views_per_day=_median([n["views_per_day"]["value"] for n in numbers]),
        median_subscribers_per_day=_median(
            [n["subscribers_per_day"]["value"] for n in numbers if "subscribers_per_day" in n]
        ),
    )
