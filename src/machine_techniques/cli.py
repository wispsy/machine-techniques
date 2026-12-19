"""Inspect, compile, and invoke the bundled catalog from the terminal."""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict

from hidden_moves.adapters import CapabilityArgumentError, CapabilityResultError

from .catalog import Plan
from .grammar import CommandError
from .techniques import builtin_catalog


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="machine-techniques")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the bundled techniques")
    for name, help_text in (
        ("analyze", "list syntactic candidates for a sentence"),
        ("compile", "preview a typed invocation"),
        ("run", "explicitly execute one bundled technique"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("sentence", help="one controlled English sentence")
    return parser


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
        elif args.command == "analyze":
            payload = asdict(catalog.analyze(args.sentence))
        else:
            plan = catalog.compile(args.sentence)
            payload = (
                plan.to_dict()
                if args.command == "compile"
                else asyncio.run(catalog.execute(plan, authorize=authorize_bundled))
            )
    except CommandError as error:
        print(json.dumps({"error": error.code, "message": str(error)}), file=sys.stderr)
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
