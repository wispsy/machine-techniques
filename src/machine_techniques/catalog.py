"""Ground controlled English in an explicitly selected Hidden Moves catalog."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass, field
from types import MappingProxyType

from hidden_moves.adapters import (
    CapabilityCatalog,
    ValueValidationError,
    validate_json_value,
)

from .grammar import CommandError, Pattern, Scalar, Token, tokenize
from .references import ReferenceContext, ReferenceSlot, ResolvedReference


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
    reference_slots: tuple[ReferenceSlot, ...] = ()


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
    references: tuple[ResolvedReference, ...] = ()


@dataclass(frozen=True, slots=True)
class Plan:
    """A catalog-bound preview of one invocation."""

    sentence: str
    invocation: Invocation
    _owner: object = field(repr=False)

    def to_dict(self) -> dict[str, object]:
        preview: dict[str, object] = {
            "sentence": self.sentence,
            "technique": self.invocation.technique,
            "move": self.invocation.move,
            "arguments": dict(self.invocation.arguments),
            "canonical": self.invocation.canonical,
        }
        if self.invocation.references:
            preview["references"] = [
                asdict(reference) for reference in self.invocation.references
            ]
        return preview


@dataclass(frozen=True, slots=True)
class _Registered:
    technique: Technique
    canonical: Pattern
    patterns: tuple[Pattern, ...]
    reference_kinds: Mapping[str, str]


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
            reference_kinds = {}
            for slot in technique.reference_slots:
                if (
                    slot.argument not in canonical.slots
                    or slot.argument in reference_kinds
                    or not isinstance(slot.kind, str)
                    or not slot.kind.strip()
                ):
                    raise ValueError(
                        f"Invalid or duplicate reference slot {slot.argument!r} for {technique.id!r}."
                    )
                reference_kinds[slot.argument] = slot.kind
            entries[technique.id] = _Registered(
                technique, canonical, patterns, MappingProxyType(reference_kinds)
            )
        self._entries = MappingProxyType(entries)

    def techniques(self) -> tuple[Technique, ...]:
        return tuple(entry.technique for entry in self._entries.values())

    def _matches(
        self, tokens: tuple[Token, ...]
    ) -> list[tuple[_Registered, dict[str, Token]]]:
        matches = []
        seen = set()
        for entry in self._entries.values():
            for pattern in entry.patterns:
                arguments = pattern.match(tokens)
                if arguments is None:
                    continue
                bindings = tuple(
                    (
                        name,
                        json.dumps(token.value),
                        name in entry.reference_kinds and token.is_pronoun,
                    )
                    for name, token in sorted(arguments.items())
                )
                identity = (entry.technique.id, bindings)
                if identity not in seen:
                    seen.add(identity)
                    matches.append((entry, arguments))
        return matches

    def analyze(self, sentence: str) -> Analysis:
        """Find syntactic candidates without consulting or invoking implementations."""
        matches = self._matches(tokenize(sentence))
        candidates = tuple(sorted({entry.technique.id for entry, _ in matches}))
        return Analysis(sentence, candidates)

    def resolve(
        self, sentence: str, *, context: ReferenceContext | None = None
    ) -> Invocation:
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

        entry, tokens = matches[0]
        arguments = {name: token.value for name, token in tokens.items()}
        canonical = arguments.copy()
        references = []
        for name, kind in sorted(entry.reference_kinds.items()):
            if context is None:
                raise CommandError(
                    "reference_context", f"Supply a reference context for {name!r}."
                )
            entity, reference = context._resolve(name, kind, tokens[name])
            arguments[name] = entity.value
            canonical[name] = entity.name
            references.append(reference)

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
            entry.canonical.render(canonical),
            tuple(references),
        )

    def compile(
        self, sentence: str, *, context: ReferenceContext | None = None
    ) -> Plan:
        """Produce an invocation preview without invoking a capability."""
        return Plan(sentence, self.resolve(sentence, context=context), self._identity)

    async def execute(
        self,
        plan: Plan,
        *,
        authorize: Callable[[Plan], bool],
        context: ReferenceContext | None = None,
    ) -> object:
        """Get an explicit decision for the verified preview, then dispatch once."""
        if not isinstance(plan, Plan) or plan._owner is not self._identity:
            raise CommandError(
                "plan",
                "Compile the plan with this technique catalog before executing it.",
            )
        has_references = bool(plan.invocation.references)
        try:
            verified = self.compile(plan.sentence, context=context)
        except CommandError as error:
            if has_references:
                raise CommandError(
                    "stale_context", f"Resolve references again. {error}"
                ) from error
            raise

        if verified != plan or (
            json.dumps(verified.to_dict(), sort_keys=True)
            != json.dumps(plan.to_dict(), sort_keys=True)
        ):
            if has_references:
                raise CommandError(
                    "stale_context", "Reference bindings changed. Compile a new plan."
                )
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
