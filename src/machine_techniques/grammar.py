"""The bounded, single-imperative command grammar."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass

Scalar = str | int | float | bool | None
MAX_COMMAND_LENGTH = 4096
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
_VARIABLE_NAME = r"[A-Za-z_][A-Za-z0-9_]{0,63}"
_VARIABLE = re.compile(r"\$(" + _VARIABLE_NAME + r")")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_SLOT = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}(['’][sS])?")
_POSSESSIVE = re.compile(r"['’][sS]$")
_TOKEN = re.compile(r"""[^ \t"]+|"(?:[^"\\]|\\.)*"(?:['’][sS])?""")
_KEYWORDS: dict[str, Scalar] = {"true": True, "false": False, "null": None}


class CommandError(ValueError):
    """An unsupported, ambiguous, or unauthorized command."""

    def __init__(
        self, code: str, message: str, *, details: dict[str, object] | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details = dict(details) if details is not None else {}

    def to_dict(self) -> dict[str, object]:
        diagnostic: dict[str, object] = {"error": self.code, "message": str(self)}
        if self.details:
            diagnostic["details"] = self.details.copy()
        return diagnostic


@dataclass(frozen=True, slots=True)
class Variable:
    name: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Token:
    literal: str | None
    value: Scalar
    possessive: bool = False
    variable: Variable | None = None

    @property
    def is_pronoun(self) -> bool:
        return self.literal in {"it", "this", "that"} and not self.possessive


def tokenize(sentence: str, *, allow_variables: bool = False) -> tuple[Token, ...]:
    if len(sentence) > MAX_COMMAND_LENGTH:
        raise CommandError(
            "syntax", f"Commands are limited to {MAX_COMMAND_LENGTH} characters."
        )
    if any(character != "\t" and not character.isprintable() for character in sentence):
        raise CommandError(
            "syntax", "Use one line and escape control characters inside quoted values."
        )

    left_stripped = sentence.lstrip(" \t")
    offset = len(sentence) - len(left_stripped)
    command = left_stripped.rstrip(" \t").removesuffix(".").rstrip(" \t")
    if not command:
        raise CommandError("syntax", "Enter one imperative command.")

    tokens = []
    position = 0
    while position < len(command):
        match = _TOKEN.match(command, position)
        if match is None:
            raise CommandError("syntax", "Expected a command token.")
        raw = match[0]
        start = offset + position
        position = match.end()
        if position < len(command) and command[position] not in " \t":
            raise CommandError("syntax", "Separate command tokens with spaces.")
        while position < len(command) and command[position] in " \t":
            position += 1

        possessive = _POSSESSIVE.search(raw) is not None
        if possessive:
            raw = raw[:-2]
        if allow_variables and (variable := _VARIABLE.fullmatch(raw)):
            tokens.append(
                Token(None, None, possessive, Variable(variable[1], start, start + len(raw)))
            )
        elif raw.startswith('"'):
            try:
                value = json.loads(raw)
                value.encode("utf-8")
            except (ValueError, UnicodeError) as error:
                raise CommandError(
                    "syntax", "Use a valid JSON string for quoted values."
                ) from error
            tokens.append(Token(None, value, possessive))
        elif _WORD.fullmatch(raw):
            literal = raw.lower()
            value = raw if possessive else _KEYWORDS.get(literal, raw)
            tokens.append(Token(literal, value, possessive))
        elif not possessive and _NUMBER.fullmatch(raw):
            try:
                value = json.loads(raw)
            except ValueError as error:
                raise CommandError(
                    "syntax", "Numeric value exceeds the interpreter limits."
                ) from error
            if isinstance(value, float) and not math.isfinite(value):
                raise CommandError("syntax", "Numeric values must be finite.")
            tokens.append(Token(None, value))
        else:
            raise CommandError("syntax", f"Unsupported command token {raw!r}.")
    return tuple(tokens)


@dataclass(frozen=True, slots=True)
class Slot:
    name: str
    possessive: bool


@dataclass(frozen=True, slots=True)
class Pattern:
    parts: tuple[str | Slot, ...]
    slots: frozenset[str]

    @classmethod
    def from_template(cls, template: str) -> Pattern:
        words = template.strip().removesuffix(".").split()
        if not words or not _WORD.fullmatch(words[0]):
            raise ValueError(
                f"A command form must start with a literal word: {template!r}"
            )

        parts: list[str | Slot] = []
        slots = set()
        for word in words:
            if match := _SLOT.fullmatch(word):
                name = match[1]
                if name in slots:
                    raise ValueError(f"Repeated argument {name!r} in {template!r}")
                slots.add(name)
                parts.append(Slot(name, match[2] is not None))
            elif _WORD.fullmatch(word):
                parts.append(word)
            else:
                raise ValueError(f"Invalid token {word!r} in command form {template!r}")
        return cls(tuple(parts), frozenset(slots))

    def match(self, tokens: tuple[Token, ...]) -> dict[str, Token] | None:
        if len(tokens) != len(self.parts):
            return None
        arguments = {}
        for part, token in zip(self.parts, tokens):
            if isinstance(part, Slot):
                if part.possessive != token.possessive:
                    return None
                arguments[part.name] = token
            elif token.possessive or part.lower() != token.literal:
                return None
        return arguments

    def render(self, arguments: dict[str, Scalar]) -> str:
        words = [
            json.dumps(arguments[part.name]) + ("'s" if part.possessive else "")
            if isinstance(part, Slot)
            else part
            for part in self.parts
        ]
        return " ".join(words) + "."
