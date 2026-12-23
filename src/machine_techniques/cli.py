"""Inspect, compile, and invoke the bundled catalog from the terminal."""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from hidden_moves.adapters import CapabilityArgumentError, CapabilityResultError

from .catalog import Plan
from .grammar import CommandError
from .program import MAX_PROGRAM_LENGTH
from .techniques import builtin_catalog


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="machine-techniques")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the bundled techniques")
    commands.add_parser("vocabulary", help="export the versioned bundled vocabulary")
    discovery = commands.add_parser("discover", help="find suitable bundled techniques")
    discovery.add_argument(
        "query", nargs="?", default="", help="terms to match in technique descriptions"
    )
    discovery.add_argument("--applicable-to", help="filter by applicability category")
    discovery.add_argument(
        "--input", action="append", nargs=2, metavar=("NAME", "TYPE"),
        help="require a declared input type",
    )
    discovery.add_argument("--output", help="require a declared output type")
    discovery.add_argument("--effect", help="filter by declared effect")
    for name, help_text in (
        ("analyze", "list syntactic candidates for a sentence"),
        ("compile", "preview a typed invocation"),
        ("run", "explicitly execute one bundled technique"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("sentence", help="one controlled English sentence")
    for name, help_text in (
        ("compile-program", "preview a .mt program"),
        ("run-program", "explicitly execute a .mt program with bundled techniques"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("file", type=Path, help="a UTF-8 .mt file")
    return parser


def _read_program(path: Path) -> str:
    try:
        with path.open(encoding="utf-8") as stream:
            return stream.read(MAX_PROGRAM_LENGTH + 1)
    except (OSError, UnicodeError) as error:
        raise CommandError("program_file", str(error)) from error


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    catalog = builtin_catalog()

    def authorize_bundled(plan: Plan) -> bool:
        return plan.invocation.technique in {
            technique.id for technique in catalog.techniques()
        }

    try:
        if args.command == "list":
            payload = [asdict(technique) for technique in catalog.techniques()]
        elif args.command == "vocabulary":
            payload = catalog.export_vocabulary()
        elif args.command == "discover":
            payload = catalog.discover(
                args.query,
                applicable_to=args.applicable_to,
                inputs=dict(args.input or ()),
                output=args.output,
                effect=args.effect,
            )
        elif args.command == "analyze":
            payload = asdict(catalog.analyze(args.sentence))
        elif args.command in ("compile-program", "run-program"):
            program = catalog.compile_program(_read_program(args.file))
            payload = (
                program.to_dict()
                if args.command == "compile-program"
                else asyncio.run(catalog.execute_program(program, authorize=authorize_bundled))
            )
        else:
            plan = catalog.compile(args.sentence)
            payload = (
                plan.to_dict()
                if args.command == "compile"
                else asyncio.run(catalog.execute(plan, authorize=authorize_bundled))
            )
    except CommandError as error:
        print(json.dumps(error.to_dict()), file=sys.stderr)
        return 2
    except (CapabilityArgumentError, CapabilityResultError, ValueError) as error:
        print(
            json.dumps({"error": "execution", "message": str(error)}), file=sys.stderr
        )
        return 2

    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
