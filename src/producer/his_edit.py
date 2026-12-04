"""Order a new title and description of a published video in his project (T25, ADR 014).

`order(<project>, <video>, brief)` asks the project's own edit command (its `edit` in
`config/projects.toml`, run in its live checkout) for a new YouTube title and description.
The producer gives only a brief (an aim, at most 300 characters) and the numbers it rests
on; the project's writer job writes the words in his manner, he approves them in the
project's bot, the project publishes the postpilot release `edit/<episode>-<n>`, and
postpilot changes the video. The order is logged as `his-NNNN` (field `edit`) and reported
in Telegram; `producer undo his-N` asks the project to put back what that edit replaced.
"""

from __future__ import annotations

import re
import shlex
import subprocess
from collections.abc import Callable, Sequence
from datetime import datetime

from producer import bot, numbers, plan
from producer.config import Config, Project
from producer.grow import DONE, UNDONE, Action, Log, _stamp
from producer.his import PREFIX, ApplyError, _say

FIELD = "edit"
MAX_BRIEF = 300
TAG = re.compile(r"^edit/([a-z0-9]+(?:-[a-z0-9]+)*)-([0-9]+)$")
Run = Callable[..., subprocess.CompletedProcess[str]]


def _project(cfg: Config, name: str) -> Project:
    project = cfg.project(name)
    if project.kind != "his":
        raise ApplyError(f"{name} is not his project: own channels are not edited this way")
    if project.checkout is None or not project.edit:
        raise ApplyError(f"project {name!r} names no checkout or edit command in the config")
    return project


def _video(cfg: Config, project: str, video_id: str) -> numbers.Video:
    for video in numbers.videos(cfg, project):
        if video.video_id == video_id:
            return video
    raise ApplyError(f"{video_id}: no such video of {project} in the numbers (run `numbers`)")


def reason(video: numbers.Video) -> str:
    """The numbers the order rests on, as the project and his report show them."""
    seen = f"{video.views} views"
    if video.average_view_percentage is not None:
        seen += f", {video.average_view_percentage:g}% watched on average"
    return f"{video.video_id} ({video.episode_id}), published {video.published_at[:10]}: {seen}"


def _call(project: Project, args: Sequence[str], run: Run) -> str:
    assert project.checkout is not None
    command = [*shlex.split(project.edit), *args]
    try:
        done = run(
            command, cwd=project.checkout, capture_output=True, text=True, check=False, timeout=120
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ApplyError(f"{project.name}: edit command did not run ({error})") from None
    if done.returncode != 0:
        why = (done.stderr or done.stdout).strip().splitlines()
        raise ApplyError(f"{project.name} refused: {why[-1] if why else done.returncode}")
    tag = done.stdout.strip().splitlines()[-1] if done.stdout.strip() else ""
    if not TAG.match(tag):
        raise ApplyError(f"{project.name}: edit command answered {tag!r}, not edit/<id>-<n>")
    return tag


def order(
    cfg: Config,
    name: str,
    video_id: str,
    brief: str,
    chat: bot.Chat,
    now: datetime,
    run: Run = subprocess.run,
) -> Action:
    """Ask the project for a new title and description; log and report the order."""
    brief = " ".join(brief.split())
    if not brief or len(brief) > MAX_BRIEF:
        raise ApplyError(f"a brief is 1-{MAX_BRIEF} characters (an aim, never the words)")
    project = _project(cfg, name)
    video = _video(cfg, name, video_id)
    why = reason(video)
    tag = _call(project, [video.episode_id, "--brief", brief, "--reason", why], run)
    with Log(cfg.data).edit() as log:
        action = Action(
            id=f"{PREFIX}{len(log) + 1:04d}", channel=name, field=FIELD, old=None, new=tag,
            why=f"{why}. Brief: {brief}", cost_eur=0.0, legal_doubt=False, status=DONE,
            at=_stamp(now),
        )  # fmt: skip
        log.append(action)
    _say(
        chat,
        f"Замовив нову назву й опис: {plan.NAMES.get(name, name)}, відео {video_id} "
        f"({video.episode_id}).\nЦифри: {why}\nБриф: {brief}\n"
        f"Слова пише сам проєкт, ти бачиш старе й нове в його боті; після твого «погодити» "
        f"піде реліз {tag} у postpilot.\nВідкат однією командою: producer undo {action.id}",
        now,
    )
    return action


def undo(
    cfg: Config, action: Action, chat: bot.Chat, now: datetime, run: Run = subprocess.run
) -> Action:
    """Ask the project to put back what the ordered edit replaced; log and report it."""
    if action.status != DONE:
        raise ApplyError(f"{action.id} is {action.status}, only a done order is undone")
    found = TAG.match(action.new)
    if found is None:
        raise ApplyError(f"{action.id}: {action.new!r} is not an edit release")
    episode, n = found.group(1), found.group(2)
    project = _project(cfg, action.channel)
    tag = _call(project, [episode, "--undo", n, "--reason", f"undo of {action.id}"], run)
    with Log(cfg.data).edit() as log:
        for a in log:
            if a.id == action.id:
                a.status, a.undone_at, a.revert_pr = UNDONE, _stamp(now), tag
                action = a
    _say(
        chat,
        f"Відкочую {action.id}: {plan.NAMES.get(action.channel, action.channel)}, {episode} "
        f"отримає назву й опис, які були до {action.new}. Реліз {tag} іде в postpilot "
        f"без нового тексту й без кнопки: це слова, які ти вже погодив.",
        now,
    )
    return action
