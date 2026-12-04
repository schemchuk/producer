"""The audit of his projects (T19, ADR 013, spec F9): `producer his audit`.

For each project: its `stats/v1` numbers (T05) and the public data of its videos and channel
(T10) are measured by code; `claude -p` reads them with the lever map and the vendored
yt-audit guide and names the one lever that matters most. The page is one Telegram message.

Rules as code (ADR 009, `knowledge/his/audit.yaml`): under `min_videos` published videos the
page says "not enough data" and no model is asked. The model never sees a title, a post or a
line (AC13): only numbers and measures of the packaging. A page that names a lever off the
map, runs over `max_chars`, or carries a run of words from a title is refused, not sent.
"""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml
from brain.claude import ClaudeError, Job

from producer import learning, numbers
from producer.config import REPO_ROOT, Config
from producer.findings import Asker
from producer.learning import Kind
from producer.levers import LeverMap, ProjectLevers
from producer.youtube import Client

RULES_FILE = REPO_ROOT / "knowledge" / "his" / "audit.yaml"
VENDOR = REPO_ROOT / "skills" / "vendor"
GUIDES = ("yt-audit", "yt-package", "yt-script", "yt-shorts", "yt-plan")
JOB = Job("audit", timeout=10 * 60)
FOLDER = Path("records") / "his"
BERLIN = ZoneInfo("Europe/Berlin")
NAMES = {"hivewood": "Hivewood", "beekeeper": "Фабрика пасічника"}
_DURATION = re.compile(r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")
_WORD = re.compile(r"\w+")
RUN = 4  # words in a row from a title that a page may not carry


class AuditError(Exception):
    """The rules are wrong, or the page broke one of them."""


@dataclass(frozen=True)
class Rules:
    min_videos: int
    recent: int
    max_chars: int


@cache
def load_rules(path: Path = RULES_FILE) -> Rules:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        rules = Rules(int(doc["min_videos"]), int(doc["recent"]), int(doc["max_chars"]))
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError) as error:
        raise AuditError(f"{path}: {error}") from error
    if rules.min_videos < 1 or rules.recent < rules.min_videos or rules.max_chars < 500:
        raise AuditError(f"{path}: needs 1 <= min_videos <= recent and max_chars >= 500")
    return rules


@dataclass(frozen=True)
class Video:
    video_id: str
    published_at: datetime
    duration_s: float
    views: int
    likes: int | None
    comments: int | None
    average_view_percentage: float | None  # from the project's export, when it has one
    title: str  # kept only to guard the page; never given to the model
    description_chars: int
    tags: int

    def measures(self) -> dict[str, Any]:
        """What the model may see of this video: numbers, and the title only as measures."""
        words = self.title.split()
        return {
            "video_id": self.video_id,
            "published_berlin": self.published_at.astimezone(BERLIN).strftime("%Y-%m-%d %H:%M"),
            "duration_s": self.duration_s,
            "views": self.views,
            "likes": self.likes,
            "comments": self.comments,
            "average_view_percentage": self.average_view_percentage,
            "title_chars": len(self.title),
            "title_words": len(words),
            "title_caps_words": sum(1 for w in words if len(w) > 1 and w.isupper()),
            "title_has_digit": any(c.isdigit() for c in self.title),
            "description_chars": self.description_chars,
            "tags": self.tags,
        }


@dataclass(frozen=True)
class Channel:
    subscribers: int | None
    videos: int | None
    views: int | None
    shared: bool


@dataclass
class Facts:
    project: str
    videos: list[Video] = field(default_factory=list)
    channel: Channel | None = None
    exported: int = 0  # videos in the project's `stats/v1` export


@dataclass
class Page:
    project: str
    text: str
    enough: bool
    lever: str | None = None
    path: Path | None = None


def seconds(duration: str) -> float:
    """ISO 8601 duration (`PT1M5S`) in seconds; 0 when it cannot be read."""
    found = _DURATION.match(duration or "")
    if not found:
        return 0.0
    days, hours, minutes, secs = (float(g) if g else 0.0 for g in found.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + secs


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _video(item: dict[str, Any], avp: float | None) -> Video:
    snippet, stats = item.get("snippet", {}), item.get("statistics", {})
    published = datetime.fromisoformat(str(snippet["publishedAt"]).replace("Z", "+00:00"))
    return Video(
        video_id=str(item["id"]),
        published_at=published,
        duration_s=seconds(item.get("contentDetails", {}).get("duration", "")),
        views=_int(stats.get("viewCount")) or 0,
        likes=_int(stats.get("likeCount")),
        comments=_int(stats.get("commentCount")),
        average_view_percentage=avp,
        title=str(snippet.get("title", "")),
        description_chars=len(str(snippet.get("description", ""))),
        tags=len(snippet.get("tags") or []),
    )


def gather(
    cfg: Config, project: ProjectLevers, client: Client, rules: Rules | None = None
) -> Facts:
    """The project's newest videos with public numbers, and its channel's totals.

    The export names the project's videos. On a channel of its own every upload is the
    project's, so the uploads playlist adds the videos the export has not reached yet; on a
    shared channel only the exported videos are read.
    """
    rules = rules or load_rules()
    exported = numbers.videos(cfg, project.name)
    avp = {v.video_id: v.average_view_percentage for v in exported}
    public = client.videos([v.video_id for v in exported]) if exported else {}
    facts = Facts(project.name, exported=len(exported))
    channel_ids = {str(i["snippet"]["channelId"]) for i in public.values() if "snippet" in i}
    if len(channel_ids) == 1:
        channel_id = channel_ids.pop()
        item = client.channels([channel_id]).get(channel_id, {})
        stats = item.get("statistics", {})
        facts.channel = Channel(
            _int(stats.get("subscriberCount")),
            _int(stats.get("videoCount")),
            _int(stats.get("viewCount")),
            project.shared_channel,
        )
        playlist = item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        if playlist and not project.shared_channel:
            more = [i for i in client.uploads(playlist) if i not in public]
            public |= client.videos(more) if more else {}
    videos = [_video(item, avp.get(vid)) for vid, item in public.items() if "snippet" in item]
    videos.sort(key=lambda v: v.published_at, reverse=True)
    facts.videos = videos[: rules.recent]
    return facts


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def summary(facts: Facts) -> dict[str, Any]:
    """The project's numbers in a few figures, counted by code (the model only reads them)."""
    videos = facts.videos
    views = sum(v.views for v in videos)
    liked = [v for v in videos if v.likes is not None]
    talked = [v for v in videos if v.comments is not None]
    dates = sorted(v.published_at for v in videos)
    gaps = [(b - a).total_seconds() / 86400 for a, b in zip(dates, dates[1:], strict=False)]
    hours = Counter(v.published_at.astimezone(BERLIN).strftime("%H:%M") for v in videos)
    avp = [v.average_view_percentage for v in videos if v.average_view_percentage is not None]

    def per100(part: int, whole: int) -> float | None:
        return round(100 * part / whole, 2) if whole else None

    gap = _median(gaps)
    return {
        "videos": len(videos),
        "videos_in_export": facts.exported,
        "views_total": views,
        "views_median": _median([float(v.views) for v in videos]),
        "average_view_percentage_median": _median(avp),
        "likes_per_100_views": per100(
            sum(v.likes or 0 for v in liked), sum(v.views for v in liked)
        ),
        "comments_per_100_views": per100(
            sum(v.comments or 0 for v in talked), sum(v.views for v in talked)
        ),
        "duration_median_s": _median([v.duration_s for v in videos]),
        "days_between_uploads_median": round(gap, 2) if gap is not None else None,
        "usual_publish_time_berlin": hours.most_common(1)[0][0] if hours else None,
    }


def task(facts: Facts, project: ProjectLevers) -> str:
    """The model's input: numbers, packaging measures and the lever map. No title text."""
    doc = {
        "project": facts.project,
        "shared_channel": project.shared_channel,
        "channel": None
        if facts.channel is None
        else {
            "subscribers": facts.channel.subscribers,
            "videos": facts.channel.videos,
            "views": facts.channel.views,
        },
        "summary": summary(facts),
        "videos_newest_first": [v.measures() for v in facts.videos],
        "levers": [
            {
                "id": lever.id,
                "group": lever.group,
                "what": lever.what,
                "now": lever.now,
                "range": lever.range_text(),
                "words": lever.words,
            }
            for lever in project.levers
        ],
    }
    guides = "\n\n".join(
        f"### {name}\n\n{(VENDOR / name / 'SKILL.md').read_text(encoding='utf-8')}"
        for name in GUIDES
    )
    return (
        f"## The project\n\n```json\n{json.dumps(doc, indent=2, ensure_ascii=False)}\n```\n\n"
        f"## Reading guides (MIT, vendored)\n\n{guides}"
    )


def _words(text: str) -> list[str]:
    return _WORD.findall(text.casefold())


def leaks(text: str, titles: list[str]) -> list[str]:
    """Runs of `RUN` words (or a whole shorter title) from a title that `text` carries."""
    page = f" {' '.join(_words(text))} "
    found = []
    for title in titles:
        words = _words(title)
        runs = [words[i : i + RUN] for i in range(len(words) - RUN + 1)] or [words]
        for run in runs:
            piece = " ".join(run)
            if len(piece) >= 8 and f" {piece} " in page:
                found.append(piece)
    return found


def _n(value: float | int | None, suffix: str = "") -> str:
    if value is None:
        return "—"
    return f"{value:g}{suffix}" if isinstance(value, float) else f"{value}{suffix}"


def _head(facts: Facts, today: str) -> list[str]:
    s = summary(facts)
    lines = [
        f"{NAMES.get(facts.project, facts.project)}: аудит {today}",
        f"Відео: {s['videos']} (з утриманням в експорті: {s['videos_in_export']}). "
        f"Перегляди: {s['views_total']}, медіана {_n(s['views_median'])} на відео.",
        f"Середній % перегляду: {_n(s['average_view_percentage_median'], '%')}. "
        f"Лайки на 100 переглядів: {_n(s['likes_per_100_views'])}, "
        f"коментарі: {_n(s['comments_per_100_views'])}.",
        f"Довжина: медіана {_n(s['duration_median_s'], ' с')}. Ритм: раз на "
        f"{_n(s['days_between_uploads_median'])} дн., зазвичай о "
        f"{s['usual_publish_time_berlin'] or '—'} (Берлін).",
    ]
    if facts.channel is not None:
        c = facts.channel
        line = (
            f"Канал: {_n(c.subscribers)} підписників, {_n(c.videos)} відео, "
            f"{_n(c.views)} переглядів."
        )
        if c.shared:
            line += " Канал спільний з його власними відео: це не числа проєкту."
        lines.append(line)
    return lines


def page_text(
    facts: Facts,
    project: ProjectLevers,
    answer: dict[str, Any] | None,
    today: str,
    rules: Rules,
) -> str:
    lines = _head(facts, today)
    if answer is None:
        lines.append(
            f"Замало даних: {len(facts.videos)} відео з числами, треба {rules.min_videos}. "
            "Важіль не вибираю, щоб не гадати."
        )
        return "\n".join(lines)
    lever = project.lever(answer["lever"])
    brief = " Лише бриф для письменника проєкту, слова пише він." if lever.words else ""
    lines += [
        f"Де стоїть: {answer['stands']}",
        f"Головний важіль: {lever.id}. {answer['why']}",
        f"Цього тижня: {answer['this_week']}{brief}",
    ]
    if answer["works"]:
        lines.append("Що вже працює:")
        lines += [f"• {item}" for item in answer["works"]]
    lines.append(f"Поки не чіпати: {answer['not_yet']}")
    return "\n".join(lines)


def audit(
    cfg: Config,
    project: ProjectLevers,
    client: Client,
    asker: Asker,
    now: datetime,
    rules: Rules | None = None,
) -> Page:
    """One project's page; the model is asked only when there are enough videos."""
    rules = rules or load_rules()
    facts = gather(cfg, project, client, rules)
    today = now.astimezone(BERLIN).strftime("%Y-%m-%d")
    if len(facts.videos) < rules.min_videos:
        return Page(project.name, page_text(facts, project, None, today, rules), enough=False)
    answer = asker.ask(JOB, task(facts, project))
    if answer["lever"] not in {lever.id for lever in project.levers}:
        raise ClaudeError(f"audit: lever {answer['lever']!r} is not on {project.name}'s map")
    text = page_text(facts, project, answer, today, rules)
    if len(text) > rules.max_chars:
        raise AuditError(f"{project.name}: page has {len(text)} characters, max {rules.max_chars}")
    leaked = leaks(text, [v.title for v in facts.videos])
    if leaked:
        raise AuditError(f"{project.name}: page carries words of a title, refused: {leaked[0]!r}")
    return Page(project.name, text, enough=True, lever=answer["lever"])


def write(cfg: Config, page: Page, now: datetime) -> Path:
    """Keep the page in the data clone: `records/his/audit-<date>-<project>.md`."""
    folder = cfg.data / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"audit-{now.astimezone(BERLIN):%Y-%m-%d}-{page.project}.md"
    path.write_text(page.text + "\n", encoding="utf-8")
    page.path = path
    return path


def run(
    cfg: Config,
    lever_map: LeverMap,
    client: Client,
    asker: Asker,
    now: datetime,
    names: list[str] | None = None,
    rules: Rules | None = None,
) -> list[Page]:
    """Pages for the named projects, or every project of kind "his"."""
    wanted = names or [p.name for p in cfg.projects if p.kind == "his"]
    plans = [lever_map.project(cfg.project(name).name) for name in wanted]
    numbers.refresh(cfg, wanted)
    return [audit(cfg, plan, client, asker, now, rules) for plan in plans]


def message(page: Page, today: date, period: learning.Period | None = None) -> tuple[str, Kind]:
    """The page as a Telegram message: "working" in the learning month (T12), else "report"."""
    period = period or learning.load()
    if period.active(today):
        return learning.working(period, today, page.text.splitlines()), "working"
    return page.text, "report"
