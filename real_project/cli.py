"""Argument parsing helpers for the example CLI."""

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="real-project")
    parser.add_argument("--count", type=int, default=1)
    return parser


def parse_count(arguments: list[str]) -> int:
    options = build_parser().parse_args(arguments)
    if options.count < 0:
        raise ValueError("count must be non-negative")
    return options.count
