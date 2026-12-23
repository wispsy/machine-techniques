"""Parse bounded .mt programs without binding or invoking capabilities."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass

from .grammar import (
    MAX_COMMAND_LENGTH,
    CommandError,
    Scalar,
    Token,
    _VARIABLE_NAME,
    tokenize,
)

MAX_PROGRAM_LENGTH = 32_768
MAX_STATEMENTS = 64
MAX_BRANCH_DEPTH = 8
_LET = re.compile(r"let (" + _VARIABLE_NAME + r") *= *(.+)")
_IF = re.compile(r"if \$(" + _VARIABLE_NAME + r") *== *(.+):")


@dataclass(frozen=True, slots=True)
class Action:
    """One imperative and an optional name for its result."""

    line: int
    sentence: str
    tokens: tuple[Token, ...]
    result: str | None


@dataclass(frozen=True, slots=True)
class Conditional:
    """Select a block based on a preceding named result and a scalar literal."""

    line: int
    name: str
    value: Scalar
    then: tuple[Action | Conditional, ...]
    otherwise: tuple[Action | Conditional, ...]


@dataclass(frozen=True, slots=True)
class Program:
    """A parsed .mt program with lexical names checked in both arms."""

    source: str
    statements: tuple[Action | Conditional, ...]


@dataclass(frozen=True, slots=True)
class _Line:
    number: int
    depth: int
    text: str


def _syntax(message: str, line: int | None = None) -> CommandError:
    return CommandError("program_syntax", message, details={"line": line} if line else None)


def parse_program(source: str) -> Program:
    """Parse a .mt source string and validate its lexical result scope."""
    if len(source) > MAX_PROGRAM_LENGTH:
        raise _syntax(f"Programs are limited to {MAX_PROGRAM_LENGTH} characters.")
    lines = []
    for number, raw in enumerate(source.split("\n"), 1):
        text = raw.removesuffix("\r").rstrip(" \t")
        stripped = text.lstrip(" ")
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(text) - len(stripped)
        if indent % 4 or stripped.startswith("\t"):
            raise _syntax("Indent each block with four spaces.", number)
        if len(stripped) > MAX_COMMAND_LENGTH:
            raise _syntax(f"Statements are limited to {MAX_COMMAND_LENGTH} characters.", number)
        lines.append(_Line(number, indent // 4, stripped))
    if not lines:
        raise _syntax("Enter at least one statement.")
    if len(lines) > 2 * MAX_STATEMENTS:
        raise _syntax(f"Programs are limited to {MAX_STATEMENTS} statements.")
    parser = _Parser(lines)
    return Program(source, parser.block(0, set()))


class _Parser:
    def __init__(self, lines: list[_Line]) -> None:
        self.lines = lines
        self.position = 0
        self.count = 0

    def block(self, depth: int, names: set[str]) -> tuple[Action | Conditional, ...]:
        statements: list[Action | Conditional] = []
        while self.position < len(self.lines):
            line = self.lines[self.position]
            if line.depth < depth:
                break
            if line.depth != depth:
                raise _syntax("Unexpected indentation.", line.number)
            self.position += 1
            self.count += 1
            if self.count > MAX_STATEMENTS:
                raise _syntax(f"Programs are limited to {MAX_STATEMENTS} statements.", line.number)
            if line.text.startswith("if "):
                statements.append(self.conditional(line, names))
            else:
                statements.append(self.action(line, names))
        return tuple(statements)

    def conditional(self, line: _Line, names: set[str]) -> Conditional:
        if line.depth >= MAX_BRANCH_DEPTH:
            raise _syntax(f"Branches may nest up to {MAX_BRANCH_DEPTH} levels.", line.number)
        match = _IF.fullmatch(line.text)
        if match is None:
            raise _syntax("Use 'if $result == <JSON scalar>:' for a branch.", line.number)
        name, literal = match.groups()
        self.require_name(name, names, line.number)
        try:
            value = json.loads(literal)
            if isinstance(value, str):
                value.encode("utf-8")
            if type(value) not in (str, int, float, bool, type(None)) or (
                isinstance(value, float) and not math.isfinite(value)
            ):
                raise ValueError
        except (ValueError, RecursionError) as error:
            raise _syntax("Compare with a finite JSON scalar.", line.number) from error
        then = self.required_block(line, names)
        otherwise = ()
        if self.position < len(self.lines):
            following = self.lines[self.position]
            if following.depth == line.depth and following.text == "else:":
                self.position += 1
                otherwise = self.required_block(following, names)
        return Conditional(line.number, name, value, then, otherwise)

    def required_block(self, header: _Line, names: set[str]) -> tuple[Action | Conditional, ...]:
        statements = self.block(header.depth + 1, names.copy())
        if not statements:
            raise _syntax("Enter at least one indented statement in the branch.", header.number)
        return statements

    @staticmethod
    def require_name(name: str, names: set[str], line: int) -> None:
        if name not in names:
            raise _syntax(f"Result ${name} must be defined earlier in this scope.", line)

    def action(self, line: _Line, names: set[str]) -> Action:
        name = None
        sentence = line.text
        if sentence == "else:":
            raise _syntax("An 'else:' must follow an 'if' at the same indentation.", line.number)
        if sentence.startswith("let "):
            match = _LET.fullmatch(sentence)
            if match is None:
                raise _syntax("Use 'let name = <imperative>' to name a result.", line.number)
            name, sentence = match.groups()
            if name in names:
                raise _syntax(f"Result ${name} is already defined in this scope.", line.number)
        try:
            tokens = tokenize(sentence, allow_variables=True)
        except CommandError as error:
            raise _syntax(str(error), line.number) from error
        for token in tokens:
            if token.variable is not None:
                self.require_name(token.variable.name, names, line.number)
        if name is not None:
            names.add(name)
        return Action(line.number, sentence, tokens, name)
