"""Ground controlled English in an explicitly selected Hidden Moves catalog."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from hidden_moves.adapters import (
    CapabilityCatalog,
    ValueValidationError,
    validate_json_value,
)

from .grammar import CommandError, Pattern, Scalar, Token, tokenize


@dataclass(frozen=True, slots=True)
class Technique:
    """Vocabulary and applicability metadata for one selected capability."""

    id: str
    move: str
    description: str
    canonical: str
    forms: tuple[str, ...] = ()
    preconditions: tuple[str, ...] = ()
    applicable_to: tuple[str, ...] = ()
    effects: tuple[str, ...] = ()
    deterministic: bool | None = None


@dataclass(frozen=True, slots=True)
class Analysis:
    """The technique IDs matched by a sentence before argument validation."""

    sentence: str
    candidates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Invocation:
    """An unambiguous command and its schema-validated arguments."""

    technique: str
    move: str
    arguments: Mapping[str, Scalar]
    canonical: str


@dataclass(frozen=True, slots=True)
class Plan:
    """A catalog-bound preview of one invocation."""

    sentence: str
    invocation: Invocation
    _owner: object = field(repr=False)

    def to_dict(self) -> dict[str, object]:
        return {
            "sentence": self.sentence,
            "technique": self.invocation.technique,
            "move": self.invocation.move,
            "arguments": dict(self.invocation.arguments),
            "canonical": self.invocation.canonical,
        }


@dataclass(frozen=True, slots=True)
class _Registered:
    technique: Technique
    canonical: Pattern
    patterns: tuple[Pattern, ...]


class TechniqueCatalog:
    """Compile and execute commands within a fixed capability selection."""

    def __init__(
        self, capabilities: CapabilityCatalog, techniques: Iterable[Technique]
    ) -> None:
        self._capabilities = capabilities
        self._identity = object()
        entries: dict[str, _Registered] = {}
        for technique in techniques:
            if not technique.id or technique.id in entries:
                raise ValueError(f"Missing or duplicate technique ID {technique.id!r}.")
            schema = capabilities.describe(technique.move).input_schema
            if schema is None or schema.get("type") != "object":
                raise ValueError(f"{technique.move!r} needs an object input schema.")

            canonical = Pattern.from_template(technique.canonical)
            patterns = (
                canonical,
                *(Pattern.from_template(form) for form in technique.forms),
            )
            required = set(schema.get("required", ()))
            properties = set(schema.get("properties", {}))
            if not required <= canonical.slots <= properties:
                raise ValueError(
                    f"Command arguments for {technique.id!r} must match its capability schema."
                )
            if any(pattern.slots != canonical.slots for pattern in patterns):
                raise ValueError(
                    f"All forms for {technique.id!r} must bind the same arguments."
                )
            entries[technique.id] = _Registered(technique, canonical, patterns)
        self._entries = MappingProxyType(entries)

    def techniques(self) -> tuple[Technique, ...]:
        return tuple(entry.technique for entry in self._entries.values())

    def _matches(
        self, tokens: tuple[Token, ...]
    ) -> list[tuple[_Registered, dict[str, Scalar]]]:
        matches = []
        for entry in self._entries.values():
            for pattern in entry.patterns:
                arguments = pattern.match(tokens)
                if arguments is not None:
                    result = (entry, arguments)
                    if result not in matches:
                        matches.append(result)
        return matches

    def analyze(self, sentence: str) -> Analysis:
        """Find syntactic candidates without consulting or invoking implementations."""
        matches = self._matches(tokenize(sentence))
        candidates = tuple(sorted({entry.technique.id for entry, _ in matches}))
        return Analysis(sentence, candidates)

    def resolve(self, sentence: str) -> Invocation:
        """Resolve a single match and validate its scalar arguments."""
        matches = self._matches(tokenize(sentence))
        if not matches:
            raise CommandError(
                "unsupported", "The sentence does not match a registered command form."
            )
        if len(matches) > 1:
            names = ", ".join(sorted({entry.technique.id for entry, _ in matches}))
            raise CommandError(
                "ambiguous", f"The sentence has multiple interpretations among {names}."
            )

        entry, arguments = matches[0]
        technique = entry.technique
        schema = self._capabilities.describe(technique.move).input_schema
        try:
            validate_json_value(schema, arguments, "$arguments")
        except ValueValidationError as error:
            raise CommandError("arguments", str(error)) from error
        return Invocation(
            technique.id,
            technique.move,
            MappingProxyType(arguments),
            entry.canonical.render(arguments),
        )

    def compile(self, sentence: str) -> Plan:
        """Produce an invocation preview without invoking a capability."""
        return Plan(sentence, self.resolve(sentence), self._identity)

    async def execute(self, plan: Plan, *, authorize: Callable[[Plan], bool]) -> object:
        """Get an explicit decision for the verified preview, then dispatch once."""
        if not isinstance(plan, Plan) or plan._owner is not self._identity:
            raise CommandError(
                "plan",
                "Compile the plan with this technique catalog before executing it.",
            )
        verified = self.compile(plan.sentence)
        if verified != plan:
            raise CommandError("plan", "The plan differs from the compiled invocation.")
        if authorize(verified) is not True:
            raise CommandError(
                "denied", f"Execution denied for {verified.invocation.technique!r}."
            )

        invocation = verified.invocation
        result = self._capabilities.invoke(invocation.move, invocation.arguments)
        if inspect.isawaitable(result):
            result = await result
        return self._capabilities.serialize_result(invocation.move, result)
