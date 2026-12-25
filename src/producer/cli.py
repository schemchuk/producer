"""Command line entry point: `producer`."""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from brain.claude import ClaudeAuthError, ClaudeError

from producer import __version__, config, contracts, findings, numbers, quality


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="producer",
        description="Producer of an AI video studio.",
    )
    parser.add_argument("--version", action="version", version=f"producer {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("projects", help="list the projects in config/projects.toml")
    numbers_cmd = commands.add_parser(
        "numbers", help="read the stats/v1 files of his projects into the cache"
    )
    numbers_cmd.add_argument(
        "--project", action="append", default=[], help="read only this project (repeatable)"
    )
    money_cmd = commands.add_parser(
        "money", help="each project's distance to YouTube paying it (T45): watch hours, Shorts"
    )
    money_cmd.add_argument(
        "--project", action="append", default=[], help="only this project (repeatable)"
    )
    eleven_cmd = commands.add_parser(
        "eleven", help="ElevenLabs credits: the month, each project's quota and spend (T49)"
    )
    eleven_cmd.add_argument(
        "--no-write", action="store_true", help="print only, keep the quota file as it is"
    )
    fallbacks_cmd = commands.add_parser(
        "fallbacks", help="the day's fallbacks and refusals of the studio's units, to him (T50)"
    )
    fallbacks_cmd.add_argument("--day", help="YYYY-MM-DD, default today (local)")
    fallbacks_cmd.add_argument("--dry-run", action="store_true", help="print, send nothing")
    findings_cmd = commands.add_parser(
        "findings", help="find quality moments in the cached curves, write findings/<date>.json"
    )
    findings_cmd.add_argument(
        "--project", action="append", default=[], help="only this project (repeatable)"
    )
    commands.add_parser(
        "scan",
        help="today's market scan: queries -> channels -> the rule -> cards (the timer's job)",
    )
    commands.add_parser("cards", help="statistics over the market cards (no network)")
    commands.add_parser("gate", help="may a new channel be proposed now, and why not (no network)")
    propose_cmd = commands.add_parser(
        "propose", help="write a channel proposal from the cards and send it with так / ні"
    )
    propose_cmd.add_argument(
        "--dry-run", action="store_true", help="write the page to proposals/, send nothing"
    )
    launch_cmd = commands.add_parser(
        "launch", help="launch a channel after his так: repos, postpilot PR, his steps one by one"
    )
    launch_cmd.add_argument("proposal", help="the channel proposal id, e.g. channel-<slug>")
    launch_cmd.add_argument(
        "--dry-run", action="store_true", help="show the plan and what is done, create nothing"
    )
    launch_cmd.add_argument("--done", metavar="STEP", help="mark one of his steps done, go on")
    act_cmd = commands.add_parser(
        "act", help="change a setting of an own channel, log it, report it (undo by `undo`)"
    )
    act_cmd.add_argument("channel", help="own channel id, e.g. channel-<slug>")
    act_cmd.add_argument(
        "setting", help="title, cover, schedule, format, director-style, series/<name>"
    )
    act_cmd.add_argument("value", help="the new value, one line")
    act_cmd.add_argument("--why", required=True, help="the reason, sent with the report")
    act_cmd.add_argument("--cost", type=float, default=0.0, help="EUR it costs (asks him above 0)")
    act_cmd.add_argument("--legal-doubt", action="store_true", help="ask him first: legal doubt")
    undo_cmd = commands.add_parser("undo", help="undo an action (default: the latest done one)")
    undo_cmd.add_argument(
        "action", nargs="?", help="the action id: act-0003 (own channel) or his-0004 (his project)"
    )
    commands.add_parser("actions", help="the action log of own channels (no network)")
    record_cmd = commands.add_parser(
        "record", help="set one month of a project's records: costs, income, production time"
    )
    record_cmd.add_argument("project", help="his project, an own channel, or `studio` (shared)")
    record_cmd.add_argument("month", help="YYYY-MM")
    record_cmd.add_argument(
        "--cost", action="append", default=[], metavar="WHAT=EUR", help="a cost (repeatable)"
    )
    record_cmd.add_argument("--income", type=float, help="income in EUR")
    record_cmd.add_argument("--minutes", type=int, help="production time in minutes")
    records_cmd = commands.add_parser(
        "records", help="monthly records per project and for all projects together"
    )
    records_cmd.add_argument("--project", action="append", default=[], help="only this project")
    records_cmd.add_argument("--month", help="only this month, YYYY-MM")
    learn_cmd = commands.add_parser(
        "learn", help="daily lessons to knowledge/: each alone, kept only if all tests pass"
    )
    commands.add_parser(
        "improve", help="daily: find the weakest point of the learning, fix it by PR (T34)"
    )
    learn_cmd.add_argument(
        "--dry-run", action="store_true", help="list the lessons it would try, change nothing"
    )
    undo_lesson_cmd = commands.add_parser(
        "undo-lesson", help="revert a kept lesson (git revert, tests must pass)"
    )
    undo_lesson_cmd.add_argument("lesson", help="the lesson id, e.g. lesson-0001")
    commands.add_parser("lessons", help="the lesson log: kept, dropped, undone (no network)")
    commands.add_parser("learning", help="the learning month: dates, today's day (no network)")
    commands.add_parser(
        "skills", help="check the vendored skills: pinned, text only, reviewed (no network)"
    )
    models_cmd = commands.add_parser(
        "models", help="the free models' trial: batches, accepted share, models (no network)"
    )
    models_cmd.add_argument(
        "--review", action="store_true", help="after the trial: Claude checks cards, asks him"
    )
    commands.add_parser("quota", help="YouTube Data API units spent today (no network)")
    his_cmd = commands.add_parser("his", help="growth of his projects (spec F9, ADR 013)")
    his = his_cmd.add_subparsers(dest="his_command")
    his.add_parser("levers", help="the lever map; places checked in the local checkouts")
    audit_cmd = his.add_parser(
        "audit", help="one page per project: where it stands, the lever that matters most"
    )
    audit_cmd.add_argument(
        "--project", action="append", default=[], help="only this project (repeatable)"
    )
    audit_cmd.add_argument(
        "--dry-run", action="store_true", help="print the pages; send and keep nothing"
    )
    plan_cmd = his.add_parser(
        "plan", help="this week's growth plan: at most one lever per project, by rules"
    )
    plan_cmd.add_argument(
        "--project", action="append", default=[], help="only this project (repeatable)"
    )
    plan_cmd.add_argument("--dry-run", action="store_true", help="print the plan; keep nothing")
    apply_cmd = his.add_parser(
        "apply", help="make a plan item a merged PR in its project (undo: `producer undo his-N`)"
    )
    apply_cmd.add_argument(
        "plan_id", nargs="?", help="<date>-<project>; default: every open item of the newest plan"
    )
    apply_cmd.add_argument("--legal-doubt", action="store_true", help="ask him first: legal doubt")
    edit_cmd = his.add_parser(
        "edit",
        help="order a new title and description of a video from its project's writer job "
        "(undo: `producer undo his-N`)",
    )
    edit_cmd.add_argument("project", help="his project, e.g. hivewood")
    edit_cmd.add_argument("video", help="the YouTube video id")
    edit_cmd.add_argument("--brief", required=True, help="the aim, at most 300 characters")
    comments_cmd = his.add_parser(
        "comments",
        help="sort new comments and ask each project's own job for his replies (he approves)",
    )
    comments_cmd.add_argument(
        "--project", action="append", default=[], help="only this project (repeatable)"
    )
    comments_cmd.add_argument(
        "--dry-run", action="store_true", help="read and sort; ask nothing, keep nothing"
    )
    commands.add_parser(
        "daily-findings", help="numbers -> findings, pushed, no message (the 08:30 timer's job)"
    )
    commands.add_parser("weekly", help="numbers, findings and a Telegram report (the timer's job)")
    commands.add_parser("bot", help="run the Telegram bot (long polling, owner only)")
    ask_cmd = commands.add_parser(
        "ask", help="ask him in the bot: one question and the answers that work, as buttons (T44)"
    )
    ask_cmd.add_argument("id", help="question id: a-z, 0-9, '-', up to 40 characters")
    ask_cmd.add_argument("question", help="context lines, then the question ending with '?'")
    ask_cmd.add_argument("options", nargs="+", help="2-4 answers, each up to 40 characters")
    ask_cmd.add_argument("--silence", help="the answer 7 days of silence mean (one of them)")
    asked_cmd = commands.add_parser(
        "asked", help="the questions asked in the bot and his answers (no network)"
    )
    asked_cmd.add_argument("id", nargs="?", help="one question; default all")
    commands.add_parser(
        "replies", help="his free-text answers sent to the bot, unread ones (marks them read)"
    )
    return parser


def _bot() -> int:
    import signal
    import threading

    from brain.telegram import Telegram, TelegramError

    from producer import bot, grow

    try:
        cfg = config.load()
        telegram = Telegram(bot.load_config())
    except (config.ConfigError, TelegramError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    with telegram:
        telegram.set_commands(bot.menu())
        print(f"bot @{telegram.get_me()} serves chat {telegram.config.chat_id}")
        try:
            bot.serve(
                telegram, telegram, cfg.data, stop,
                after=lambda now: grow.settle(cfg.data, telegram, now),
            )  # fmt: skip
        except KeyboardInterrupt:
            pass
    return 0


def _projects() -> int:
    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    print(f"data: {cfg.data}")
    for project in cfg.projects:
        if project.stats is None:
            stats = "no stats export yet"
        elif project.stats.is_dir():
            stats = f"stats: {project.stats}"
        else:
            stats = f"stats: {project.stats} (not there yet)"
        print(f"{project.name} [{project.kind}] {stats}")
    return 0


def _percent(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}%"


def _money(names: list[str]) -> int:
    from datetime import date

    from producer import money

    try:
        cfg = config.load()
        report = numbers.refresh(cfg, names)
        rules = money.load()
    except (config.ConfigError, money.YppFileError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    today = date.today()
    cached = numbers.videos(cfg)
    for project in sorted(report.read):
        print("\n".join(money.lines(money.distance(project, cached, today, rules), rules, today)))
    for name in report.no_export:
        print(f"{name}: no stats export yet")
    return 0


def _eleven(write: bool, fetch: object = None) -> int:
    from producer import eleven

    try:
        settings = eleven.load()
        get = fetch or eleven.fetcher(eleven.read_key(settings.key))
        rep = eleven.report(settings, eleven.account(get))  # type: ignore[arg-type]
    except eleven.ElevenError as error:
        # The old quota file stays: assembly goes on by it, nothing downstream breaks.
        print(f"eleven: {error}; the quota file is kept as it was", file=sys.stderr)
        return 1
    print("\n".join(eleven.text(rep)))
    if write:
        eleven.write(settings.ledger, eleven.ledger(rep, settings, datetime.now(UTC)))
        print(f"quota file: {settings.ledger}")
    return 0


def _fallbacks(
    day: str | None,
    dry_run: bool,
    entries: object = None,
    chat: object = None,
    rendered: object = None,
    now: datetime | None = None,
    through: Path | None = None,
) -> int:
    """The neighbours' fallbacks, one message to him; none when all is clean (T50).

    Without `day` it reads from where the last sent run stopped (T52)."""
    from datetime import date

    from producer import bot, fallbacks, learning

    now = (now or datetime.now()).astimezone()
    try:
        when = date.fromisoformat(day) if day else now.date()
    except ValueError:
        print(f"fallbacks: not a date: {day!r}", file=sys.stderr)
        return 2
    through = through or fallbacks.THROUGH.expanduser()
    if day:
        since = datetime(when.year, when.month, when.day).astimezone()
        until = min(now, datetime(when.year, when.month, when.day, 23, 59, 59).astimezone())
    else:
        since, until = fallbacks.window(through, now), now

    def done() -> int:
        if not day and not dry_run:
            fallbacks.mark(through, until)
        return 0

    try:
        read = entries if entries is not None else fallbacks.read_journal(since, until)
    except fallbacks.FallbacksError as error:
        print(f"fallbacks: {error}", file=sys.stderr)
        return 1
    if rendered is None:
        from producer import config

        try:
            projects = config.load().projects
        except config.ConfigError as error:
            print(f"fallbacks: {error}", file=sys.stderr)
            return 1
        rendered = fallbacks.rendered_in({p.name: p.checkout for p in projects if p.checkout})
    events = fallbacks.scan(read, rendered, until)  # type: ignore[arg-type]
    text = fallbacks.message(events, when, None if day else since)
    if not text:
        print(f"{when.isoformat()}: clean, nothing sent")
        return done()
    print(text)
    if dry_run:
        return 0
    kind: learning.Kind = "working" if learning.load().active(when) else "report"
    try:
        if chat is None:
            from brain.telegram import Telegram

            with Telegram(bot.load_config()) as telegram:
                bot.send_report(telegram, text, kind)
        else:
            bot.send_report(chat, text, kind)  # type: ignore[arg-type]
    except Exception as error:  # noqa: BLE001 - the journal keeps why it was not sent
        print(f"not sent: {error}", file=sys.stderr)
        return 1
    return done()


def _numbers(names: list[str]) -> int:
    try:
        cfg = config.load()
        report = numbers.refresh(cfg, names)
        cached = numbers.videos(cfg)
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    read = {name: set(ids) for name, ids in report.read.items()}
    for (project, episode), items in numbers.by_episode(cached).items():
        if project not in read:
            continue
        print(f"{project} {episode}")
        for v in items:
            plan = v.plan_id or "no plan"
            retention = "curve" if v.retention_status == "ok" else "not enough data"
            counters = " (public counters)" if v.totals_source == "public" else ""
            print(
                f"  {v.video_id} {v.published_at[:10]} views {v.views}{counters}"
                f" avg {_percent(v.average_view_percentage)} {retention} [{plan}] {v.look}"
            )
    for name in report.no_export:
        print(f"{name}: no stats export yet")
    total = sum(len(ids) for ids in read.values())
    print(f"read {total} video(s) into {numbers.cache_path(cfg)}")
    for skipped in report.skipped:
        print(f"skipped {skipped.path}: {skipped.reason}", file=sys.stderr)
    return 1 if report.skipped else 0


def _findings(names: list[str], asker: findings.Asker | None = None) -> int:
    try:
        cfg = config.load()
        for name in names:
            cfg.project(name)
        run = findings.run(cfg, asker or findings.claude(), names)
    except (config.ConfigError, quality.RulesError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    except ClaudeAuthError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ClaudeError, contracts.ContractError) as error:
        print(f"no findings written: {error}", file=sys.stderr)
        return 1
    for name, n in run.not_enough.items():
        print(f"{name}: not enough data ({n} video(s) with a curve)")
    for item in run.findings:
        target = " ".join(f"{k.removesuffix('_id')} {v}" for k, v in item["target"].items())
        moment = item["moment"]
        print(
            f"{item['source']['project']} {item['source']['video_id']}"
            f" {moment['start_s']}-{moment['end_s']}s {target}"
            f" {item['rule']} [{item['confidence']}]"
        )
    print(f"{len(run.findings)} finding(s) in {run.path}")
    return 0


def _gate() -> int:
    from producer import gate

    try:
        cfg = config.load()
        verdict = gate.check(cfg.data)
    except (config.ConfigError, gate.GateError) as error:
        print(f"gate error: {error}", file=sys.stderr)
        return 2
    for channel in verdict.channels:
        state = "monetized" if channel.monetized else "not monetized"
        print(f"{channel.id}: {state}, {len(channel.income)} month(s) of income")
    if verdict.open:
        print("gate open: a new channel may be proposed")
        return 0
    print("gate closed:")
    for reason in verdict.reasons:
        print(f"  {reason}")
    return 1


def _propose(dry_run: bool) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, gate, learning, propose, weekly

    now = datetime.now(UTC)
    try:
        cfg = config.load()
        if dry_run:
            result = propose.run(cfg, findings.claude(), now)
        else:
            learning.allow("proposal", now.date())
            with Telegram(bot.load_config()) as telegram:
                result = propose.run(cfg, findings.claude(), now, telegram)
    except (config.ConfigError, gate.GateError, learning.LearningError, TelegramError) as e:
        print(f"no proposal: {e}", file=sys.stderr)
        return 2
    except ClaudeAuthError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ClaudeError, contracts.ContractError, ValueError) as error:
        print(f"no proposal: {error}", file=sys.stderr)
        return 1
    if result.path:
        print(f"page: {result.path}")
    for reason in result.refused:
        print(f"not sent: {reason}", file=sys.stderr)
    if result.sent:
        print(f"sent {result.proposal_id}: waits for так / ні, 7 days")
    problem = weekly.commit_data(cfg, now, ("proposals", "records"), "channel proposal")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 1 if result.refused else 0


def _ask(ask_id: str, question: str, options: list[str], silence: str | None) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, learning, weekly

    now = datetime.now(UTC)
    try:
        cfg = config.load()
        bot.check_question(question, options, silence)
        with Telegram(bot.load_config()) as telegram:
            bot.ask(telegram, bot.Store(cfg.data), ask_id, question, options, now, silence)
    except (config.ConfigError, ValueError, learning.LearningError, TelegramError) as error:
        print(f"not asked: {error}", file=sys.stderr)
        return 1
    print(f"asked {ask_id}: {len(options)} answers; `producer asked {ask_id}` shows his")
    problem = weekly.commit_data(cfg, now, ("records",), f"question {ask_id}")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 0


def _asked(ask_id: str | None) -> int:
    from producer import bot

    try:
        items = bot.Store(config.load().data).all()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    questions = [p for p in items.values() if p.options is not None]
    if ask_id:
        questions = [p for p in questions if p.id == ask_id]
        if not questions:
            print(f"no question {ask_id!r}", file=sys.stderr)
            return 1
    for p in questions:
        when = f" {p.decided_at} ({p.how})" if p.decided_at else ""
        print(f"{p.id}: {p.status}{when}  [{' | '.join(p.options or [])}]")
    if not questions:
        print("no questions asked")
    return 0


def _launch(proposal_id: str, dry_run: bool, step: str | None) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, launch, learning, weekly

    now = datetime.now(UTC)
    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    code = 0
    try:
        if dry_run:
            found = launch.find(cfg.data, proposal_id)
            plan = launch.plan(found, now.date().isoformat())
            state = launch.State(cfg.data, proposal_id)
            print(f"{proposal_id} ({found.status}): plan only, nothing is created")
        else:
            if step:
                launch.done(cfg.data, proposal_id, step, now)
            with Telegram(bot.load_config()) as telegram:
                plan, state = launch.run(cfg.data, proposal_id, telegram, now)
    except (launch.LaunchError, learning.LearningError, TelegramError) as error:
        print(f"launch stopped: {error}", file=sys.stderr)
        code = 1
    else:
        for s in plan.steps:
            mark = "done" if s.id in state.done else "sent" if s.id in state.sent else "todo"
            print(f"[{mark}] {s.id} ({s.who}): {s.text}")
            if s.link:
                print(f"       {s.link}")
    if not dry_run:
        problem = weekly.commit_data(cfg, now, ("records",), "channel launch")
        if problem:
            print(f"data not saved to the repo: {problem}", file=sys.stderr)
            code = 1
    return code


def _act(channel: str, setting: str, value: str, why: str, cost: float, doubt: bool) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, gate, grow, learning, weekly

    now = datetime.now(UTC)
    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    code = 0
    try:
        with Telegram(bot.load_config()) as telegram:
            done = grow.act(cfg.data, channel, setting, value, why, telegram, now, cost, doubt)
    except (grow.GrowError, gate.GateError, learning.LearningError, TelegramError) as error:
        print(f"act refused: {error}", file=sys.stderr)
        return 1
    if done.status == grow.WAITS:
        print(f"{done.id} waits for his так (sent with так / ні)")
    else:
        print(f"{done.id} done: {channel} {setting} = {done.new} (was {done.old}); reported")
    problem = weekly.commit_data(cfg, now, ("records",), "channel action")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        code = 1
    return code


def _undo(action_id: str | None) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, grow, learning, weekly

    now = datetime.now(UTC)
    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    if action_id is None:
        finished = [a for a in grow.Log(cfg.data).all() if a.status == grow.DONE]
        action_id = finished[-1].id if finished else None
    if action_id is not None and action_id.startswith("his-"):
        return _his_undo(cfg, action_id, now)
    try:
        with Telegram(bot.load_config()) as telegram:
            done = grow.undo(cfg.data, telegram, now, action_id)
    except (grow.GrowError, learning.LearningError, TelegramError) as error:
        print(f"undo refused: {error}", file=sys.stderr)
        return 1
    print(f"{done.id} undone: {done.channel} {done.field} = {done.old}; reported")
    problem = weekly.commit_data(cfg, now, ("records",), "undo channel action")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 0


def _actions() -> int:
    from producer import grow

    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    log = grow.Log(cfg.data).all()
    if not log:
        print("no actions yet")
    for a in log:
        print(f"{a.id} [{a.status}] {a.at} {a.channel} {a.field}: {a.old} -> {a.new} ({a.why})")
    return 0


def _known(cfg: config.Config) -> tuple[str, ...]:
    from producer import gate

    own = tuple(c.id for c in gate.check(cfg.data).channels)
    return tuple(p.name for p in cfg.projects) + own


def _record(
    project: str, month: str, costs: list[str], income: float | None, minutes: int | None
) -> int:
    from producer import gate, records, weekly

    try:
        cfg = config.load()
        parsed = {}
        for item in costs:
            name, eq, eur = item.partition("=")
            if not eq:
                raise records.RecordsError(f"a cost is WHAT=EUR, not {item!r}")
            try:
                parsed[name.strip()] = float(eur)
            except ValueError as error:
                raise records.RecordsError(f"cost {name!r}: {eur!r} is not a number") from error
        entry = records.record(
            cfg.data, project, month, _known(cfg), parsed or None, income, minutes
        )
    except (config.ConfigError, gate.GateError, records.RecordsError) as error:
        print(f"record refused: {error}", file=sys.stderr)
        return 1
    income_text = "-" if entry.income is None else f"{entry.income:.2f}"
    print(
        f"{project} {month}: costs {entry.cost:.2f} EUR, income {income_text} EUR, "
        f"{entry.minutes} min"
    )
    problem = weekly.commit_data(cfg, datetime.now(UTC), ("records",), "monthly records")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 0


def _records(names: list[str], month: str | None) -> int:
    from producer import gate, records

    try:
        cfg = config.load()
        chosen = names or records.projects(cfg.data, _known(cfg))
        per, every = records.overview(cfg.data, chosen, month)
    except (config.ConfigError, gate.GateError, records.RecordsError) as error:
        print(f"records error: {error}", file=sys.stderr)
        return 2
    print(f"records {month or 'all months'} (EUR, minutes)")
    for name, t in per.items():
        print(
            f"  {name}: costs {t.cost:.2f}, income {t.income:.2f}, net {t.net:.2f}, {t.minutes} min"
        )
    print(
        f"all projects: costs {every.cost:.2f}, income {every.income:.2f}, net {every.net:.2f}, "
        f"{every.minutes} min"
    )
    return 0


def _learning() -> int:
    from producer import learning

    try:
        period = learning.load()
    except learning.LearningError as error:
        print(f"learning error: {error}", file=sys.stderr)
        return 2
    today = datetime.now(UTC).date()
    print(f"learning month {period.start} .. {period.end} (end not included), {period.days} days")
    if period.active(today):
        print(f"today day {period.day(today)}: only 'working' and 'request' messages are sent")
    elif today < period.start:
        print("not started yet")
    else:
        print("over: reports and proposals may be sent")
    return 0


def _quota() -> int:
    from producer import youtube

    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2

    def offline(endpoint: str, params: object) -> dict[str, object]:
        raise youtube.YouTubeError("quota reads the cache only")

    with youtube.Client(youtube.cache_path(cfg), offline) as client:
        print(f"quota day {client.day()} (Pacific time)")
        print(f"spent {client.spent()} of {youtube.DAILY_UNITS}")
        print(f"  scan {client.spent('scan')} of {youtube.SCAN_UNITS}")
        print(f"  own {client.spent('own')}")
    return 0


def _scan() -> int:
    from producer import freellm, scan, weekly, youtube

    try:
        cfg = config.load()
        client = youtube.open_client(cfg, "scan")
        writer = freellm.writer(cfg.data, findings.claude())
    except (config.ConfigError, youtube.YouTubeError, freellm.ModelsError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    try:
        with client:
            report = scan.run(cfg, client, writer)
            spent = client.spent("scan")
    except ClaudeAuthError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (scan.QueriesError, ClaudeError, contracts.ContractError, youtube.YouTubeError) as e:
        print(f"scan failed: {e}", file=sys.stderr)
        return 1
    print(f"queries {len(report.queries)}: {', '.join(report.queries) or '-'}")
    print(
        f"channels checked {report.checked}, new cards {len(report.new)}, "
        f"updated {len(report.updated)}; scan units today {spent}"
    )
    for channel_id in report.new:
        print(f"  new {channel_id}")
    if report.stopped:
        print(f"stopped early: {report.stopped}")
    problem = weekly.commit_data(cfg, datetime.now(UTC), ("cards", "records"), "market scan")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 0


def _models(review: bool) -> int:
    from producer import bot, freellm

    try:
        cfg = config.load()
        models = freellm.load()
    except (config.ConfigError, freellm.ModelsError) as error:
        print(f"models error: {error}", file=sys.stderr)
        return 2
    now = datetime.now(UTC)
    if review:
        from brain.telegram import Telegram, TelegramError

        try:
            with Telegram(bot.load_config()) as telegram:
                text = freellm.review(cfg.data, findings.claude(), telegram, now)
        except (ClaudeError, TelegramError, ValueError) as error:
            print(f"review failed: {error}", file=sys.stderr)
            return 1
        print(text or f"not due: the trial runs to {models.trial_end}, or he was already asked")
        return 0
    r = freellm.report(cfg.data)
    on = freellm.free_on(cfg.data, models, now.date())
    print(f"trial to {models.trial_end}; free writer {'on' if on else 'off'}")
    for job, writer in models.jobs.items():
        print(f"  {job}: {writer}")
    share = f"{100 * r.accepted / r.batches:.0f}%" if r.batches else "-"
    print(f"batches {r.batches}, accepted {r.accepted} ({share}), back to Claude {r.fallbacks}")
    print(f"Claude calls saved {r.accepted}")
    if r.models:
        print("models: " + ", ".join(f"{m} {n}" for m, n in r.models))
    if r.reasons:
        print("fallback reasons: " + ", ".join(f"{m} {n}" for m, n in r.reasons))
    return 0


def _cards() -> int:
    from producer import scan

    try:
        cfg = config.load()
        docs = scan.cards(cfg)
    except (config.ConfigError, contracts.ContractError) as error:
        print(f"cards error: {error}", file=sys.stderr)
        return 2
    s = scan.summary(docs, datetime.now(UTC).date())
    print(f"cards {s.cards}, new in the last 7 days {s.new_this_week}")
    if not docs:
        return 0
    print("languages: " + ", ".join(f"{k} {n}" for k, n in s.languages))
    print("rule met: " + ", ".join(f"{k} {n}" for k, n in s.met))
    print(
        f"median views per day {s.median_views_per_day}, "
        f"subscribers per day {s.median_subscribers_per_day}"
    )
    if s.tools:
        print("tools: " + ", ".join(f"{k} {n}" for k, n in s.tools))
    return 0


def _his_judge(
    cfg: config.Config, now: datetime, dry_run: bool, chat: object | None = None, hub: Any = None
) -> Any:
    """Judge his projects' changes (T26): undo the ones that hurt, lessons for the ones that
    helped. A dry run judges and writes nothing."""
    import tempfile

    from producer import bot, his, his_learn, learn, levers, plan

    settings = his_learn.settings(learn.load_settings())
    knowledge = config.REPO_ROOT / "knowledge"
    lever_map = levers.load()
    if dry_run:
        return his_learn.run(cfg, lever_map, plan.load_rules(), settings, knowledge, None, now)
    with tempfile.TemporaryDirectory(prefix="producer-learn-") as work:

        def run(telegram: Any) -> Any:
            def undo(action_id: str) -> Any:
                return his.undo(
                    cfg, lever_map, action_id, telegram, hub or his.GitHub(), now, Path(work)
                )

            return his_learn.run(
                cfg, lever_map, plan.load_rules(), settings, knowledge, undo, now
            )  # fmt: skip

        if chat is not None:
            return run(chat)
        from brain.telegram import Telegram

        with Telegram(bot.load_config()) as telegram:
            return run(telegram)


def _learn(dry_run: bool) -> int:
    from brain.telegram import TelegramError

    from producer import (
        bot,
        contracts,
        his,
        his_learn,
        learn,
        learning,
        levers,
        patterns,
        plan,
        scan,
        weekly,
    )

    now = datetime.now(UTC)
    market_moved = True  # unknown counts as moved: he hears of it
    his_errors = (his.ApplyError, levers.LeverError, plan.PlanError, ValueError, TelegramError)
    try:
        cfg = config.load()
        if dry_run:
            settings = learn.load_settings()
            lessons, note = learn.market_lessons(cfg, settings, config.REPO_ROOT)
            try:
                judged = _his_judge(cfg, now, dry_run=True)
            except his_errors as error:
                print(f"his projects: not judged: {error}")
            else:
                lessons += judged.lessons
                for line in his_learn.lines(judged):
                    print(f"would judge: {line}")
                for line in judged.notes:
                    print(f"waiting: {line}")
            for lesson in lessons:
                print(f"would try ({lesson.source}): {lesson.title}: {lesson.why}")
            for line in ([note] if note else []) + learn.waiting(cfg):
                print(f"waiting: {line}")
            found, cards = patterns.load(), scan.cards(cfg)
            by_format, loose = patterns.stats(cards, found), patterns.unmatched(cards, found)
            for line in patterns.lines(by_format, found, len(cards), {}, loose):
                print(line)
            return 0
        his_lines: list[str] = []
        his_notes: list[str] = []
        more: list[learn.Lesson] = []
        try:
            judged = _his_judge(cfg, now, dry_run=False)
        except his_errors as error:
            his_lines = [f"зміни в його проєктах не оцінено: {str(error)[:300]}"]
        else:
            his_lines, more, his_notes = his_learn.lines(judged), judged.lessons, judged.notes
        summary = learn.run(cfg, now=now, more=more)
        summary.his = his_lines
        summary.waiting = his_notes + summary.waiting
        try:
            summary.market, market_moved = patterns.run(cfg, now.date())
        except (patterns.PatternsError, contracts.ContractError) as error:
            summary.market = [f"Ринок: картки не зведено: {str(error)[:300]}"]
    except (config.ConfigError, learn.LearnError, scan.QueriesError) as error:
        summary = learn.Summary(problem=str(error))
    else:
        problem = weekly.commit_data(cfg, now, ("records",), "learning run")
        if problem and not summary.problem:
            summary.problem = f"журнал уроків не збережено: {problem}"
    text, kind = learn.message(summary, learning.load(), now)
    print(text)
    if not learn.worth_sending(summary, market_moved, now):
        return 0
    from brain.telegram import Telegram

    with Telegram(bot.load_config()) as telegram:
        bot.send_report(telegram, text, kind)
    return 1 if summary.problem else 0


def _improve() -> int:
    """The daily run that improves the learning itself (T34): one line for him."""
    from brain.telegram import Telegram

    from producer import bot, his, improve, learning, weekly

    now = datetime.now(UTC)
    cfg = config.load()
    outcome = improve.run(cfg, now.date(), his.GitHub())
    weekly.commit_data(cfg, now, ("records",), "improve run")
    print(outcome.line)
    kind: learning.Kind = "working" if learning.load().active(now.date()) else "report"
    with Telegram(bot.load_config()) as telegram:
        bot.send_report(telegram, outcome.line, kind)
    return 0 if outcome.status in ("merged", "nothing") else 1


def _undo_lesson(lesson_id: str) -> int:
    from producer import learn, weekly

    now = datetime.now(UTC)
    try:
        cfg = config.load()
        entry = learn.undo(cfg, lesson_id, now=now)
    except (config.ConfigError, learn.LearnError) as error:
        print(f"undo-lesson failed: {error}", file=sys.stderr)
        return 1
    print(f"{entry['id']} undone: {entry['title']}")
    problem = weekly.commit_data(cfg, now, ("records",), "undo lesson")
    if problem:
        print(f"log not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 0


def _lessons() -> int:
    from producer import learn

    try:
        items = learn.read_log(config.load())
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    if not items:
        print("no lessons yet")
    for e in items:
        print(f"{e['id']} {e['date']} {e['status']:<8} {e['source']:<8} {e['title']}")
    return 0


def _skills() -> int:
    from producer import skills

    try:
        issues = skills.check()
        names = sorted(skills.load_lock())
    except skills.SkillsError as error:
        print(f"skills check failed: {error}", file=sys.stderr)
        return 2
    bad = {i.skill for i in issues}
    for name in names:
        print(f"{name}: {'issues' if name in bad else 'ok'}")
    for issue in issues:
        print(issue, file=sys.stderr)
    return 1 if issues else 0


def _his_levers() -> int:
    from producer import levers

    try:
        cfg = config.load()
        lever_map = levers.load()
    except (config.ConfigError, levers.LeverError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    bad = 0
    for name, project in lever_map.projects.items():
        print(f"{name} ({project.repo}):")
        for lever in project.levers:
            words = " words" if lever.words else ""
            print(f"  {lever.group:<10} {lever.id:<17} {lever.range_text()}{words}")
            print(f"  {'':<10} {'':<17} at {lever.place}")
        try:
            stats = cfg.project(name).stats
        except config.ConfigError:
            stats = None
        if stats is None or not stats.parent.is_dir():
            print("  places not checked: no local checkout")
            continue
        for problem in levers.missing_places(project, stats.parent):
            print(f"  place not found: {problem}", file=sys.stderr)
            bad += 1
    return 1 if bad else 0


def _his_audit(
    names: list[str],
    dry_run: bool,
    asker: findings.Asker | None = None,
    chat: object | None = None,
    now: datetime | None = None,
) -> int:
    from producer import audit, bot, learning, levers, weekly, youtube

    now = now or datetime.now(UTC)
    try:
        cfg = config.load()
        lever_map = levers.load()
        with youtube.open_client(cfg, "own") as client:
            pages = audit.run(cfg, lever_map, client, asker or findings.claude(), now, names)
    except (config.ConfigError, levers.LeverError, quality.RulesError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    except ClaudeAuthError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ClaudeError, audit.AuditError, youtube.YouTubeError) as error:
        print(f"no audit: {error}", file=sys.stderr)
        return 1
    for page in pages:
        print(page.text, end="\n\n")
    if dry_run:
        return 0
    for page in pages:
        audit.write(cfg, page, now)
    problem = weekly.commit_data(cfg, now, ("records",), "his audit")
    if problem:
        print(f"data not saved: {problem}", file=sys.stderr)
    messages = [audit.message(page, now.date()) for page in pages]
    try:
        if chat is None:
            from brain.telegram import Telegram

            with Telegram(bot.load_config()) as telegram:
                for text, kind in messages:
                    bot.send_report(telegram, text, kind)
        else:
            for text, kind in messages:
                bot.send_report(chat, text, kind)  # type: ignore[arg-type]
    except (learning.LearningError, OSError) as error:
        print(f"not sent: {error}", file=sys.stderr)
        return 1
    return 1 if problem else 0


def _his_plan(
    names: list[str],
    dry_run: bool,
    asker: findings.Asker | None = None,
    now: datetime | None = None,
) -> int:
    from producer import levers, plan, weekly

    now = now or datetime.now(UTC)
    try:
        cfg = config.load()
        lever_map = levers.load()
        rules = plan.load_rules()
        result = plan.run(cfg, lever_map, asker or findings.claude(), now, names, rules)
    except (config.ConfigError, levers.LeverError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    except ClaudeAuthError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ClaudeError, plan.PlanError, contracts.ContractError) as error:
        print(f"no plan: {error}", file=sys.stderr)
        return 1
    print("\n".join(plan.lines(result, lever_map, rules)))
    if dry_run:
        return 0
    print(f"kept in {plan.write(cfg, result)}")
    problem = weekly.commit_data(cfg, now, ("records",), "his plan")
    if problem:
        print(f"data not saved: {problem}", file=sys.stderr)
        return 1
    return 0


def _his_apply(
    plan_id: str | None,
    legal_doubt: bool,
    chat: object | None = None,
    hub: Any = None,
    now: datetime | None = None,
) -> int:
    import tempfile

    from brain.telegram import Telegram, TelegramError

    from producer import bot, grow, his, learning, levers, plan, weekly

    now = now or datetime.now(UTC)
    try:
        cfg = config.load()
        lever_map = levers.load()
        ids = [plan_id] if plan_id else his.pending(cfg, now.date())
    except (config.ConfigError, levers.LeverError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    if not ids:
        print("nothing to apply")
        return 0
    failed = 0
    with tempfile.TemporaryDirectory(prefix="producer-his-") as work:
        try:
            telegram = None if chat is not None else Telegram(bot.load_config())
            talk: Any = chat if chat is not None else telegram
            for item_id in ids:
                try:
                    action = his.apply(
                        cfg, lever_map, item_id, talk, hub or his.GitHub(), now, Path(work),
                        legal_doubt,
                    )  # fmt: skip
                    print(f"{item_id}: {action.id} {action.status} {action.pr or ''}".rstrip())
                    if action.status == grow.BLOCKED:  # the project's checks refused it (T31)
                        print(f"{item_id}: blocked by the project's checks: {action.why}",
                              file=sys.stderr)  # fmt: skip
                        failed += 1
                except (his.ApplyError, plan.PlanError, levers.LeverError) as error:
                    print(f"{item_id}: not applied: {error}", file=sys.stderr)
                    failed += 1
        except (learning.LearningError, TelegramError, ValueError) as error:
            print(f"apply stopped: {error}", file=sys.stderr)
            failed += 1
        finally:
            if chat is None and telegram is not None:
                telegram.close()
    problem = weekly.commit_data(cfg, now, ("records",), "his apply")
    if problem:
        print(f"data not saved: {problem}", file=sys.stderr)
        return 1
    return 1 if failed else 0


def _his_edit(
    project: str,
    video: str,
    brief: str,
    chat: object | None = None,
    now: datetime | None = None,
    run: Any = None,
) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, his, his_edit, learning, weekly

    now = now or datetime.now(UTC)
    try:
        cfg = config.load()
    except config.ConfigError as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    extra = {"run": run} if run is not None else {}
    try:
        if chat is None:
            with Telegram(bot.load_config()) as telegram:
                done = his_edit.order(cfg, project, video, brief, telegram, now, **extra)
        else:
            done = his_edit.order(cfg, project, video, brief, chat, now, **extra)  # type: ignore[arg-type]
    except (his.ApplyError, config.ConfigError, learning.LearningError, TelegramError) as error:
        print(f"edit not ordered: {error}", file=sys.stderr)
        return 1
    print(f"{done.id} ordered: {done.channel} {done.new}")
    problem = weekly.commit_data(cfg, now, ("records",), "his edit")
    if problem:
        print(f"data not saved: {problem}", file=sys.stderr)
        return 1
    return 0


def _his_comments(
    names: list[str],
    dry_run: bool,
    asker: findings.Asker | None = None,
    chat: object | None = None,
    now: datetime | None = None,
    run: Any = None,
) -> int:
    from brain.telegram import Telegram, TelegramError

    from producer import bot, his, his_comments, learning, weekly, youtube

    now = now or datetime.now(UTC)
    extra = {"runner": run} if run is not None else {}
    try:
        cfg = config.load()
        with youtube.open_client(cfg, "own") as client:
            results = his_comments.run(
                cfg, client, asker or findings.claude(), now, names, dry_run=dry_run, **extra
            )
    except (config.ConfigError, his_comments.CommentsError) as error:
        print(f"config error: {error}", file=sys.stderr)
        return 2
    except ClaudeAuthError as error:
        print(str(error), file=sys.stderr)
        return 3
    except (ClaudeError, his.ApplyError, youtube.YouTubeError) as error:
        print(f"no comments run: {error}", file=sys.stderr)
        return 1
    for result in results:
        print(
            f"{result.project}: read {result.read}, sorted {sum(result.groups.values())} "
            f"{dict(result.groups)}, asked {len(result.asked)}, refused {len(result.refused)}"
        )
        for comment, tag in result.asked:
            print(f"  {comment.id} ({comment.video_id}) -> {tag}")
        for comment, why in result.refused:
            print(f"  {comment.id} refused: {why}")
    if dry_run:
        return 0
    problem = weekly.commit_data(cfg, now, ("records",), "his comments")
    if problem:
        print(f"data not saved: {problem}", file=sys.stderr)
    try:
        if chat is None:
            with Telegram(bot.load_config()) as telegram:
                his_comments.report(telegram, results, now)
        else:
            his_comments.report(chat, results, now)  # type: ignore[arg-type]
    except (learning.LearningError, TelegramError, OSError) as error:
        print(f"not sent: {error}", file=sys.stderr)
        return 1
    return 1 if problem or any(r.refused for r in results) else 0


def _his_undo(
    cfg: config.Config,
    action_id: str,
    now: datetime,
    chat: object | None = None,
    hub: Any = None,
) -> int:
    import tempfile

    from brain.telegram import Telegram, TelegramError

    from producer import bot, his, learning, levers, weekly

    try:
        with tempfile.TemporaryDirectory(prefix="producer-his-") as work:
            if chat is None:
                with Telegram(bot.load_config()) as telegram:
                    done = his.undo(
                        cfg, levers.load(), action_id, telegram, hub or his.GitHub(), now,
                        Path(work),
                    )  # fmt: skip
            else:
                done = his.undo(
                    cfg, levers.load(), action_id, chat, hub or his.GitHub(), now,  # type: ignore[arg-type]
                    Path(work),
                )  # fmt: skip
    except (his.ApplyError, levers.LeverError, learning.LearningError, TelegramError) as error:
        print(f"undo refused: {error}", file=sys.stderr)
        return 1
    print(f"{done.id} undone: {done.channel} {done.field} = {done.old}; {done.revert_pr}")
    problem = weekly.commit_data(cfg, now, ("records",), "undo his change")
    if problem:
        print(f"data not saved to the repo: {problem}", file=sys.stderr)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "projects":
        return _projects()
    if args.command == "improve":
        return _improve()
    if args.command == "numbers":
        return _numbers(args.project)
    if args.command == "money":
        return _money(args.project)
    if args.command == "findings":
        return _findings(args.project)
    if args.command == "eleven":
        return _eleven(not args.no_write)
    if args.command == "fallbacks":
        return _fallbacks(args.day, args.dry_run)
    if args.command == "scan":
        return _scan()
    if args.command == "cards":
        return _cards()
    if args.command == "gate":
        return _gate()
    if args.command == "propose":
        return _propose(args.dry_run)
    if args.command == "launch":
        return _launch(args.proposal, args.dry_run, args.done)
    if args.command == "act":
        return _act(args.channel, args.setting, args.value, args.why, args.cost, args.legal_doubt)
    if args.command == "undo":
        return _undo(args.action)
    if args.command == "actions":
        return _actions()
    if args.command == "record":
        return _record(args.project, args.month, args.cost, args.income, args.minutes)
    if args.command == "records":
        return _records(args.project, args.month)
    if args.command == "learn":
        return _learn(args.dry_run)
    if args.command == "undo-lesson":
        return _undo_lesson(args.lesson)
    if args.command == "lessons":
        return _lessons()
    if args.command == "learning":
        return _learning()
    if args.command == "skills":
        return _skills()
    if args.command == "models":
        return _models(args.review)
    if args.command == "quota":
        return _quota()
    if args.command == "his":
        if args.his_command == "levers":
            return _his_levers()
        if args.his_command == "audit":
            return _his_audit(args.project, args.dry_run)
        if args.his_command == "plan":
            return _his_plan(args.project, args.dry_run)
        if args.his_command == "apply":
            return _his_apply(args.plan_id, args.legal_doubt)
        if args.his_command == "edit":
            return _his_edit(args.project, args.video, args.brief)
        if args.his_command == "comments":
            return _his_comments(args.project, args.dry_run)
        parser.parse_args(["his", "--help"])
    if args.command == "daily-findings":
        from producer import weekly

        return weekly.daily_main()
    if args.command == "weekly":
        from producer import weekly

        return weekly.main()
    if args.command == "bot":
        return _bot()
    if args.command == "ask":
        return _ask(args.id, args.question, args.options, args.silence)
    if args.command == "asked":
        return _asked(args.id)
    if args.command == "replies":
        from producer import bot

        try:
            rows = bot.unread_replies(config.load().data)
        except config.ConfigError as error:
            print(f"config error: {error}", file=sys.stderr)
            return 2
        for row in rows:
            print(f"{row['at']}  {row['text']}")
        if not rows:
            print("no unread replies")
        return 0
    parser.print_help()
    return 0
