"""Command line entry point: `producer`."""

import argparse
import sys
from collections.abc import Sequence

from producer import __version__, config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="producer",
        description="Producer of an AI video studio.",
    )
    parser.add_argument("--version", action="version", version=f"producer {__version__}")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("projects", help="list the projects in config/projects.toml")
    return parser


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


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "projects":
        return _projects()
    parser.print_help()
    return 0
