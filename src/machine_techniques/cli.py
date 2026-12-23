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
from .evaluation import evaluate_actions, evaluation_corpus
from .grammar import CommandError
from .program import MAX_PROGRAM_LENGTH
from .techniques import builtin_catalog

_MAX_PROPOSAL_FILE = 512 * 1024


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="machine-techniques")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the bundled techniques")
    commands.add_parser("vocabulary", help="export the versioned bundled vocabulary")
    commands.add_parser("evaluation-corpus", help="export the authored action evaluation cases")
    evaluation = commands.add_parser("evaluate-actions", help="evaluate explicit action proposals")
    evaluation.add_argument("file", type=Path, nargs="?", help="JSON proposals keyed by case ID")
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


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("JSON objects require distinct keys.")
    return result


def _read_proposals(path: Path) -> dict[str, object]:
    try:
        with path.open(encoding="utf-8") as stream:
            content = stream.read(_MAX_PROPOSAL_FILE + 1)
        if len(content) > _MAX_PROPOSAL_FILE:
            raise ValueError("The proposal file exceeds the input limit.")
        proposals = json.loads(content, object_pairs_hook=_unique_keys)
        if not isinstance(proposals, dict):
            raise ValueError("Expected a JSON object keyed by evaluation case ID.")
        return proposals
    except (OSError, ValueError, RecursionError) as error:
        raise CommandError("evaluation_file", str(error)) from error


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
        elif args.command == "evaluation-corpus":
            payload = evaluation_corpus()
        elif args.command == "evaluate-actions":
            payload = evaluate_actions(_read_proposals(args.file) if args.file is not None else None)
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
