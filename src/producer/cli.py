"""Command line entry point: `producer`."""

import argparse
import sys
from collections.abc import Sequence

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
    findings_cmd = commands.add_parser(
        "findings", help="find quality moments in the cached curves, write findings/<date>.json"
    )
    findings_cmd.add_argument(
        "--project", action="append", default=[], help="only this project (repeatable)"
    )
    commands.add_parser("quota", help="YouTube Data API units spent today (no network)")
    commands.add_parser("weekly", help="numbers, findings and a Telegram report (the timer's job)")
    commands.add_parser("bot", help="run the Telegram bot (long polling, owner only)")
    return parser


def _bot() -> int:
    import signal
    import threading

    from brain.telegram import Telegram, TelegramError

    from producer import bot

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
            bot.serve(telegram, telegram, cfg.data, stop)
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
            print(
                f"  {v.video_id} {v.published_at[:10]} views {v.views}"
                f" avg {_percent(v.average_view_percentage)} {retention} [{plan}]"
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "projects":
        return _projects()
    if args.command == "numbers":
        return _numbers(args.project)
    if args.command == "findings":
        return _findings(args.project)
    if args.command == "quota":
        return _quota()
    if args.command == "weekly":
        from producer import weekly

        return weekly.main()
    if args.command == "bot":
        return _bot()
    parser.print_help()
    return 0
