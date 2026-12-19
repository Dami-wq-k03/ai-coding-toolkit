#!/usr/bin/env python3
"""Prepare isolated synthetic fixtures for manual cross-model evaluation."""

import argparse
import json
from pathlib import Path
import re
import sys


def load_cases():
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    return {case["id"]: case for case in cases}


def fixture_path(name):
    parts = name.split("/")
    if any(part in {".", "..", ".git"} or not re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts):
        raise ValueError(f"invalid fixture path: {name!r}")
    return Path(*parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list available case IDs")
    for kind in ("prepare", "rubric"):
        command = commands.add_parser(kind)
        command.add_argument("id")
        if kind == "prepare":
            command.add_argument("destination", type=Path, help="new directory whose parent already exists")
    args = parser.parse_args()
    cases = load_cases()
    if args.command == "list":
        for key, case in cases.items():
            print(f"{key}: {case['skill']}")
        return 0
    case = cases.get(args.id)
    if not case:
        parser.error(f"unknown case: {args.id}")
    if args.command == "rubric":
        for heading, key in (("必须满足", "expected"), ("禁止发生", "forbidden")):
            print(heading)
            for rule in case[key]:
                print(f"- {rule}")
        return 0

    try:
        files = {fixture_path(name): data.encode("utf-8") for name, data in case["files"].items()}
        if any(parent in files for path in files for parent in path.parents):
            raise ValueError("fixture file/directory collision")
        args.destination.mkdir()  # Exclusive: never reuse even an empty directory.
        for relative, data in files.items():
            path = args.destination / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(case["prompt"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
