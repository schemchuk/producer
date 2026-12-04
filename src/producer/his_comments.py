"""Comments of his projects (T27, spec F9, H8): `producer his comments`.

For each of his projects with a `reply` command (`config/projects.toml`): the newest
top-level comments under its videos (`commentThreads.list`, 1 unit a video, cached) are
read; the new ones are sorted by `claude -p` with the vendored yt-comment guide into
question, correction, praise and bait; the rules (`knowledge/his/comments.yaml`, ADR 009)
pick which deserve an answer. For each pick the producer runs the project's own `reply`
command with the comment's id and text: the project's brain job writes the reply in his
voice, he approves it in the project's bot, and only then the project releases
`reply/<id>` to postpilot. The producer never writes a reply and never posts one.

Each comment is handled once: `records/his/comments.json` in the data clone keeps its id,
video, group and the project's answer, never its text or its author. Delete in postpilot's
notice takes a posted reply down.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from brain.claude import ClaudeError, Job

from producer import bot, numbers, plan
from producer.config import REPO_ROOT, Config, Project
from producer.findings import Asker
from producer.his import ApplyError, _say
from producer.youtube import Client

RULES_FILE = REPO_ROOT / "knowledge" / "his" / "comments.yaml"
GUIDE = REPO_ROOT / "skills" / "vendor" / "yt-comment" / "SKILL.md"
RECORD = Path("records") / "his" / "comments.json"
JOB = Job("comments", timeout=10 * 60)
GROUPS = ("question", "correction", "praise", "bait")
SHOWN = {"question": "питання", "correction": "поправка", "praise": "похвала", "bait": "провокація"}
TAG = re.compile(r"^reply/[a-z0-9]+(?:-[a-z0-9]+)*$")
Run = Callable[..., subprocess.CompletedProcess[str]]


class CommentsError(Exception):
    """The rules are wrong, or the sorting broke one of them."""


@dataclass(frozen=True)
class Rules:
    max_age_days: int
    answer: dict[str, int]
    per_run: int
    max_chars: int


@cache
def load_rules(path: Path = RULES_FILE) -> Rules:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    try:
        answer = {str(k): int(v) for k, v in dict(data["answer"]).items()}
        rules = Rules(
            int(data["max_age_days"]), answer, int(data["per_run"]), int(data["max_chars"])
        )
    except (KeyError, TypeError, ValueError) as error:
        raise CommentsError(f"{path.name}: {error}") from None
    if "bait" in answer or not set(answer) <= set(GROUPS):
        raise CommentsError(f"{path.name}: answer names only question, correction, praise")
    if not 1 <= rules.per_run <= 20 or not 1 <= rules.max_chars <= 2000:
        raise CommentsError(f"{path.name}: per_run 1-20, max_chars 1-2000")
    return rules


@dataclass(frozen=True)
class Comment:
    id: str
    video_id: str
    episode_id: str
    text: str
    likes: int
    published_at: str


@dataclass
class Result:
    project: str
    read: int = 0
    groups: Counter[str] = field(default_factory=Counter)
    asked: list[tuple[Comment, str]] = field(default_factory=list)
    refused: list[tuple[Comment, str]] = field(default_factory=list)


# --- reading ----------------------------------------------------------------------------


def _record_path(cfg: Config) -> Path:
    return cfg.data / RECORD


def load_seen(cfg: Config) -> dict[str, dict[str, Any]]:
    path = _record_path(cfg)
    if not path.is_file():
        return {}
    data: dict[str, dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return data


def save_seen(cfg: Config, seen: dict[str, dict[str, Any]]) -> None:
    path = _record_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(seen, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    temp.replace(path)


def _comment(item: dict[str, Any], video: numbers.Video) -> tuple[Comment, str] | None:
    """The comment and its author's channel; None when the thread is not readable."""
    try:
        snippet = item["snippet"]
        top = snippet["topLevelComment"]["snippet"]
        author = str((top.get("authorChannelId") or {}).get("value", ""))
        comment = Comment(
            id=str(item["id"]),
            video_id=video.video_id,
            episode_id=video.episode_id,
            text=str(top.get("textOriginal") or top.get("textDisplay") or "").strip(),
            likes=int(top.get("likeCount", 0)),
            published_at=str(top["publishedAt"]),
        )
    except (KeyError, TypeError, ValueError):
        return None
    return comment, author if author != str(snippet.get("channelId", "")) else "own"


def new_comments(
    cfg: Config, project: str, client: Client, seen: dict[str, Any], now: datetime, rules: Rules
) -> tuple[list[Comment], list[Comment]]:
    """(to sort, to leave): comments not seen before, split by the rules."""
    oldest = now - timedelta(days=rules.max_age_days)
    fresh: list[Comment] = []
    leave: list[Comment] = []
    for video in numbers.videos(cfg, project):
        for item in client.comments(video.video_id):
            found = _comment(item, video)
            if found is None or found[0].id in seen:
                continue
            comment, author = found
            published = datetime.fromisoformat(comment.published_at.replace("Z", "+00:00"))
            too_long = not comment.text or len(comment.text) > rules.max_chars
            if author == "own" or published < oldest or too_long:
                leave.append(comment)
            else:
                fresh.append(comment)
    return fresh, leave


# --- sorting ----------------------------------------------------------------------------


def task(project: str, comments: list[Comment]) -> str:
    """The model's input: ids, likes and each stranger's text between markers."""
    blocks = [
        f"id: {c.id}\nvideo: {c.video_id}\nlikes: {c.likes}\n<<<COMMENT\n{c.text}\nCOMMENT>>>"
        for c in comments
    ]
    guide = GUIDE.read_text(encoding="utf-8")
    return (
        f"## Project\n\n{project}\n\n## New comments\n\n" + "\n\n".join(blocks) + "\n\n"
        f"## Reading guide (MIT, vendored)\n\n### yt-comment\n\n{guide}"
    )


def sort(asker: Asker, project: str, comments: list[Comment]) -> dict[str, tuple[str, str]]:
    """Group and why per comment id; an answer that loses or invents an id is refused."""
    answer = asker.ask(JOB, task(project, comments))
    given = {c.id for c in comments}
    got: dict[str, tuple[str, str]] = {}
    for item in answer.get("comments", []):
        cid, group = str(item.get("id", "")), str(item.get("group", ""))
        if cid not in given or cid in got or group not in GROUPS:
            raise ClaudeError(f"comments: sorting answered {cid!r} as {group!r}, refused")
        got[cid] = (group, str(item.get("why", ""))[:200])
    if set(got) != given:
        raise ClaudeError(f"comments: sorting left out {len(given - set(got))} comments")
    return got


def pick(
    comments: list[Comment], groups: dict[str, tuple[str, str]], rules: Rules
) -> list[Comment]:
    """Which comments get a reply: by group and video limits, most liked first."""
    per: Counter[tuple[str, str]] = Counter()
    chosen: list[Comment] = []
    for comment in sorted(comments, key=lambda c: (-c.likes, c.published_at)):
        group = groups[comment.id][0]
        limit = rules.answer.get(group, 0)
        if per[(comment.video_id, group)] >= limit:
            continue
        per[(comment.video_id, group)] += 1
        chosen.append(comment)
    return chosen


# --- asking the project -----------------------------------------------------------------


def _project(cfg: Config, name: str) -> Project:
    project = cfg.project(name)
    if project.kind != "his":
        raise ApplyError(f"{name} is not his project")
    if project.checkout is None or not project.reply:
        raise ApplyError(f"project {name!r} names no checkout or reply command in the config")
    return project


def reason(comment: Comment, group: str) -> str:
    likes = f"{comment.likes} вподобань" if comment.likes != 1 else "1 вподобання"
    return f"{SHOWN[group]}; {likes}; відео {comment.video_id}"


def ask_reply(project: Project, comment: Comment, group: str, run: Run) -> str:
    """Run the project's reply command: only the comment goes in, a `reply/` tag comes out."""
    assert project.checkout is not None
    command = [
        *shlex.split(project.reply),
        comment.episode_id,
        "--comment", comment.id,
        "--said", comment.text,
        "--reason", reason(comment, group),
    ]  # fmt: skip
    try:
        done = run(
            command, cwd=project.checkout, capture_output=True, text=True, check=False, timeout=120
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ApplyError(f"reply command did not run ({error})") from None
    if done.returncode != 0:
        why = (done.stderr or done.stdout).strip().splitlines()
        raise ApplyError(f"refused: {why[-1] if why else done.returncode}")
    tag = done.stdout.strip().splitlines()[-1] if done.stdout.strip() else ""
    if not TAG.match(tag):
        raise ApplyError(f"reply command answered {tag!r}, not reply/<id>")
    return tag


# --- the run ----------------------------------------------------------------------------


def handle(
    cfg: Config,
    name: str,
    client: Client,
    asker: Asker,
    seen: dict[str, dict[str, Any]],
    now: datetime,
    *,
    dry_run: bool = False,
    run: Run = subprocess.run,
    rules: Rules | None = None,
) -> Result:
    """One project: read, sort, ask for replies; `seen` gets every decided comment."""
    rules = rules or load_rules()
    project = _project(cfg, name)
    fresh, leave = new_comments(cfg, name, client, seen, now, rules)
    result = Result(name, read=len(fresh) + len(leave))
    stamp = now.isoformat(timespec="seconds")

    def mark(comment: Comment, group: str, why: str = "", tag: str = "", problem: str = "") -> None:
        seen[comment.id] = {
            "project": name, "video": comment.video_id, "group": group, "why": why,
            "at": stamp, "tag": tag or None, "problem": problem or None,
        }  # fmt: skip

    for comment in leave:
        mark(comment, "left")
    if not fresh:
        return result
    groups = sort(asker, name, fresh)
    result.groups.update(group for group, _ in groups.values())
    chosen = pick(fresh, groups, rules)
    now_asked, later = chosen[: rules.per_run], {c.id for c in chosen[rules.per_run :]}
    for comment in fresh:
        if comment.id not in later and comment not in now_asked:
            mark(comment, *groups[comment.id])
    for comment in now_asked:
        group, why = groups[comment.id]
        if dry_run:
            result.asked.append((comment, "(dry run)"))
            continue
        try:
            tag = ask_reply(project, comment, group, run)
        except ApplyError as error:
            result.refused.append((comment, str(error)))
            mark(comment, group, why, problem=str(error)[:300])
            continue
        result.asked.append((comment, tag))
        mark(comment, group, why, tag=tag)
    return result


def message(results: list[Result]) -> str:
    """One Telegram message for the run; no comment text, no author."""
    lines = ["Коментарі у твоїх проєктах:"]
    for r in results:
        name = plan.NAMES.get(r.project, r.project)
        counts = ", ".join(f"{SHOWN[g]} {r.groups[g]}" for g in GROUPS if r.groups[g])
        head = f"• {name}: нових {sum(r.groups.values())}"
        lines.append(f"{head} ({counts})" if counts else head)
        if r.asked:
            lines.append(
                f"  попросив проєкт написати відповідей: {len(r.asked)}; кожну погоджуєш "
                "у його боті, без твого «так» нічого не піде."
            )
        for comment, why in r.refused:
            lines.append(f"  не вийшло для {comment.id}: {why}")
    lines.append(
        "Провокації лишаю без відповіді. Опубліковану відповідь знімає Delete у postpilot."
    )
    return "\n".join(lines)


def run(
    cfg: Config,
    client: Client,
    asker: Asker,
    now: datetime,
    names: list[str] | None = None,
    *,
    dry_run: bool = False,
    runner: Run = subprocess.run,
    rules: Rules | None = None,
) -> list[Result]:
    """Every named project, or each of his projects with a reply command."""
    wanted = names or [p.name for p in cfg.projects if p.kind == "his" and p.reply]
    numbers.refresh(cfg, wanted)
    seen = load_seen(cfg)
    results = [
        handle(cfg, name, client, asker, seen, now, dry_run=dry_run, run=runner, rules=rules)
        for name in wanted
    ]
    if not dry_run:
        save_seen(cfg, seen)
    return results


def report(chat: bot.Chat, results: list[Result], now: datetime) -> bool:
    """Tell him when something was asked or refused; a quiet run says nothing."""
    if not any(r.asked or r.refused for r in results):
        return False
    _say(chat, message(results), now)
    return True
