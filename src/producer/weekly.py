"""The weekly quality run (T07, ADR 002): numbers -> findings -> a short Telegram report.

During the learning month (T12, F2) the report shrinks to a "working" message: the day of
the month and one line each for video quality and the market. A run that fails sends a
request for him, the only other kind the month allows.

Since T30 every project read gets a block of views by look (classic against drawn), in the
report and in the month's "working" message alike: it is numbers, not a finding.

Since T21 the report ends with the growth plan of his projects (`producer.plan`): at most one
lever per project, kept in `records/his/<date>.json`. A plan that fails is named in the report
and does not stop the run.

Since T36 the findings are also made every morning at 08:30 by `daily` (no message), before
the director learns at 09:15, and the report gets the block "Режисер" (`producer.directing`).

Run by the systemd user timer from the live clone. The data clone's new files are committed
and pushed to the private data repo, so the director reads them and a run rolls back with
`git revert`. A run that fails still reports, with the reason.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from brain.claude import ClaudeAuthError, ClaudeError

from producer import (
    bot,
    config,
    contracts,
    directing,
    findings,
    freellm,
    learning,
    levers,
    money,
    numbers,
    plan,
    quality,
    scan,
)

KINDS = {
    "early-drop": "втрата на старті",
    "boundary-drop": "падіння на межі",
    "rewatch": "дивляться ще раз",
    "weak-finish": "слабкий фінал",
}
SURE = {"low": "низька", "medium": "середня", "high": "висока"}
WHAT = {"beat_id": "біт", "shot_id": "кадр", "line_id": "репліка"}
MAX_LINES = 10


@dataclass
class Outcome:
    text: str
    ok: bool
    kind: learning.Kind = "report"


def _line(item: dict[str, Any]) -> str:
    moment = item["moment"]
    target = ", ".join(f"{WHAT[k]} {v}" for k, v in item["target"].items())
    return (
        f"• {item['source']['video_id']} {moment['start_s']:g}–{moment['end_s']:g} с, {target}: "
        f"{KINDS.get(item['rule'], item['rule'])} (впевненість {SURE[item['confidence']]})"
    )


def report(run: findings.Run, numbers_report: numbers.Report) -> str:
    lines = ["Якість відео за тиждень."]
    for name, ids in sorted(numbers_report.read.items()):
        lines.append(f"{name}: прочитав {len(ids)} відео.")
    for name, n in run.not_enough.items():
        lines.append(f"{name}: замало даних ({n} відео з кривою утримання, треба 5).")
    if run.findings:
        lines.append(f"Знахідок: {len(run.findings)}, усі передано режисеру.")
        lines += [_line(item) for item in run.findings[:MAX_LINES]]
        if len(run.findings) > MAX_LINES:
            lines.append(f"…і ще {len(run.findings) - MAX_LINES} у файлі.")
    else:
        lines.append("Знахідок нема.")
    for skipped in numbers_report.skipped:
        lines.append(f"Пропустив файл {skipped.path.name}: він не відповідає stats/v1.")
    return "\n".join(lines)


LOOKS = {"classic": "класичний", "drawn": "мальований"}


def _count(value: float | None) -> str:
    return "—" if value is None else f"{value:.0f}"


def _look_line(look: numbers.Look, summary: numbers.LookSummary) -> str:
    if not summary.count:
        return f"• {LOOKS[look]}: ще нема."
    percent = summary.average_view_percentage
    per_video = ", ".join(
        f"{v.episode_id.split('-')[0]} {v.views}{'*' if v.totals_source == 'public' else ''}"
        for v in summary.videos
    )
    return (
        f"• {LOOKS[look]}: перегляди, медіана {_count(summary.views)}; "
        f"% перегляду {'—' if percent is None else f'{percent:.1f}%'}; "
        f"залучені {_count(summary.engaged_views)}. По відео: {per_video}."
    )


def looks_block(videos: list[numbers.Video], projects: list[str]) -> list[str]:
    """Views by look per project (T30): classic against drawn, the count of each."""
    lines: list[str] = []
    summaries = numbers.looks(v for v in videos if v.project in projects)
    for project, by_look in summaries.items():
        classic, drawn = by_look["classic"], by_look["drawn"]
        lines.append(
            f"Перегляди за виглядом, {project}: класичний {classic.count}, "
            f"мальований {drawn.count}."
        )
        lines += [_look_line("classic", classic), _look_line("drawn", drawn)]
        if drawn.count < numbers.MIN_DRAWN:
            lines.append(
                f"Порівняння: замало даних (мальованих {drawn.count}, треба {numbers.MIN_DRAWN})."
            )
        if any(v.totals_source == "public" for v in classic.videos + drawn.videos):
            lines.append("* публічні лічильники: без % перегляду і залучених.")
    return lines


def working(
    run: findings.Run,
    numbers_report: numbers.Report,
    cfg: config.Config,
    period: learning.Period,
    today: date,
) -> str:
    """The learning month's weekly "working" message: a few counts, no findings listed."""
    videos = sum(len(ids) for ids in numbers_report.read.values())
    found = len(run.findings)
    lines = [f"Якість відео: прочитав {videos} відео, знахідок {found}, усі в режисера."]
    try:
        s = scan.summary(scan.cards(cfg), today)
        lines.append(f"Ринок: карток {s.cards}, нових за тиждень {s.new_this_week}.")
    except contracts.ContractError:
        lines.append("Ринок: картки не прочитав, гляну сам.")
    return learning.working(period, today, lines)


def growth(cfg: config.Config, asker: findings.Asker, now: datetime) -> list[str]:
    """This week's growth plan of his projects on the lever map, kept; its report lines."""
    try:
        lever_map = levers.load()
        rules = plan.load_rules()
        names = [p.name for p in cfg.projects if p.kind == "his" and p.name in lever_map.projects]
        if not names:
            return []
        result = plan.run(cfg, lever_map, asker, now, names, rules)
        plan.write(cfg, result)
    except ClaudeAuthError:
        raise
    except (levers.LeverError, plan.PlanError, ClaudeError, contracts.ContractError) as error:
        return [f"План росту не склався: {error}"]
    return plan.lines(result, lever_map, rules)


def commit_data(
    cfg: config.Config,
    when: datetime,
    folders: tuple[str, ...] = ("findings", "records"),
    run: str = "weekly quality run",
) -> str | None:
    """Commit and push the run's files in the data clone; the reason when it failed."""

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(cfg.data), *args], capture_output=True, text=True, check=False
        )

    present = [name for name in folders if (cfg.data / name).is_dir()]
    if present:
        git("add", "--", *present)
    if git("diff", "--cached", "--quiet").returncode == 0:
        return None
    done = git("commit", "-q", "-m", f"data: {run} {when:%Y-%m-%d}")
    if done.returncode != 0:
        return f"commit: {done.stderr.strip()[:200]}"
    pushed = git("push", "-q")
    if pushed.returncode != 0:
        return f"push: {pushed.stderr.strip()[:200]}"
    return None


def run(cfg: config.Config, asker: findings.Asker, now: datetime | None = None) -> Outcome:
    now = now or datetime.now(UTC)
    try:
        numbers_report = numbers.refresh(cfg)
        found = findings.run(cfg, asker, now=now)
        grown = growth(cfg, asker, now)
    except ClaudeAuthError as error:
        return Outcome(f"Щотижнева перевірка якості не відбулася. {error}", False, "request")
    except (config.ConfigError, quality.RulesError, ClaudeError, contracts.ContractError) as error:
        return Outcome(f"Щотижнева перевірка якості не вдалася: {error}", False, "request")
    period = learning.load()
    kind: learning.Kind
    if period.active(now.date()):
        text, kind = working(found, numbers_report, cfg, period, now.date()), "working"
    else:
        text, kind = report(found, numbers_report), "report"
    distance = money.block(numbers.videos(cfg), sorted(numbers_report.read), now.date())
    if distance:
        text = "\n".join(distance) + "\n\n" + text
    looked = looks_block(numbers.videos(cfg), sorted(numbers_report.read))
    if looked:
        text += "\n" + "\n".join(looked)
    if grown:
        text += "\n" + "\n".join(grown)
    watched = directing.block(cfg.director, now)
    if watched:
        text += "\n" + "\n".join(watched)
    problem = commit_data(cfg, now)
    if problem:
        text += f"\nНе зміг зберегти дані в репо: {problem}"
        kind = "request"
    return Outcome(text, ok=problem is None, kind=kind)


def daily(cfg: config.Config, asker: findings.Asker, now: datetime | None = None) -> str | None:
    """The morning run (T36): numbers -> findings -> pushed; the reason when it failed."""
    now = now or datetime.now(UTC)
    try:
        numbers.refresh(cfg)
        found = findings.run(cfg, asker, now=now)
    except (
        ClaudeError,
        config.ConfigError,
        quality.RulesError,
        contracts.ContractError,
    ) as error:
        return str(error) or type(error).__name__
    print(f"{len(found.findings)} finding(s) in {found.path}")
    return commit_data(cfg, now, ("findings",), "daily findings")


def daily_main(asker: findings.Asker | None = None) -> int:
    """The timer's job: no message to him; a failure goes to the journal and exits 1."""
    try:
        problem = daily(config.load(), asker or findings.claude())
    except config.ConfigError as error:
        problem = str(error)
    if problem:
        print(f"daily findings failed: {problem}")
        return 1
    return 0


def _review(chat: bot.Chat, asker: findings.Asker | None) -> None:
    """The free models' trial end question, once, on the first weekly run after it (ADR 012)."""
    try:
        cfg = config.load()
        if freellm.review(cfg.data, asker or findings.claude(), chat, datetime.now(UTC)):
            commit_data(cfg, datetime.now(UTC), ("records",), "free models review")
    except (config.ConfigError, freellm.ModelsError, ClaudeError, ValueError) as error:
        bot.send_report(chat, f"Перевірка безкоштовних моделей не вдалася: {error}", "request")


def main(chat: bot.Chat | None = None, asker: findings.Asker | None = None) -> int:
    """Run once and report to Telegram; exit 1 when the run failed."""
    try:
        cfg = config.load()
    except config.ConfigError as error:
        outcome = Outcome(f"Щотижнева перевірка якості не вдалася: {error}", False, "request")
    else:
        outcome = run(cfg, asker or findings.claude())
    if chat is None:
        from brain.telegram import Telegram

        with Telegram(bot.load_config()) as telegram:
            bot.send_report(telegram, outcome.text, outcome.kind)
            _review(telegram, asker)
    else:
        bot.send_report(chat, outcome.text, outcome.kind)
        _review(chat, asker)
    print(outcome.text)
    return 0 if outcome.ok else 1
