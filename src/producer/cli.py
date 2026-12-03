"""Command line entry point: `producer`."""

import argparse
from collections.abc import Sequence

from producer import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="producer",
        description="Producer of an AI video studio.",
    )
    parser.add_argument("--version", action="version", version=f"producer {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0
