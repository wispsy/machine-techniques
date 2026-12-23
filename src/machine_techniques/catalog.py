"""Ground controlled English in an explicitly selected Hidden Moves catalog."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass, field, replace
from types import MappingProxyType

from hidden_moves.adapters import (
    CapabilityCatalog,
    ValueValidationError,
    validate_json_value,
)

from ._program_runtime import ProgramPlan, _compile_program, _execute_program
from .grammar import CommandError, Pattern, Scalar, Token, tokenize
from .references import ReferenceContext, ReferenceSlot, ResolvedReference, _ground_reference


def _validate_version(value: str) -> None:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("Contract versions must be nonempty strings without surrounding whitespace.")


@dataclass(frozen=True, slots=True)
class CatalogIdentity:
    """A host-assigned name and exact revision for a portable catalog."""

    id: str
    version: str

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id or self.id != self.id.strip():
            raise ValueError("A catalog ID must be a nonempty string without surrounding whitespace.")
        _validate_version(self.version)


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
    version: str | None = None
    examples: tuple[str, ...] = ()
    complexity: str | None = None
    resources: tuple[str, ...] = ()
    alternatives: tuple[str, ...] = ()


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
    canonical_replayable: bool = field(default=True, compare=False)

    def _same_call(self, other: Invocation) -> bool:
        return (
            self.technique == other.technique
            and self.move == other.move
            and self._argument_json() == other._argument_json()
            and tuple(
                (ref.argument, ref.kind, ref.entity_id) for ref in self.references
            )
            == tuple(
                (ref.argument, ref.kind, ref.entity_id) for ref in other.references
            )
        )

    def _argument_json(self) -> str:
        return json.dumps(dict(self.arguments), sort_keys=True)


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
            "canonical_replayable": self.invocation.canonical_replayable,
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
        self,
        capabilities: CapabilityCatalog,
        techniques: Iterable[Technique],
        *,
        identity: CatalogIdentity | None = None,
        capability_versions: Mapping[str, str] | None = None,
    ) -> None:
        self._capabilities = capabilities
        self._identity = object()
        self._contract_identity = identity
        versions = dict(capability_versions or {})
        if identity is None and versions:
            raise ValueError("Supply a catalog identity with capability versions.")
        for version in versions.values():
            _validate_version(version)
        entries: dict[str, _Registered] = {}
        for technique in techniques:
            if not technique.id or technique.id in entries:
                raise ValueError(f"Missing or duplicate technique ID {technique.id!r}.")
            if technique.version is not None:
                _validate_version(technique.version)
            elif identity is not None:
                raise ValueError(f"Supply a version for technique {technique.id!r}.")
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
        used_moves = {entry.technique.move for entry in entries.values()}
        if identity is not None and set(versions) != used_moves:
            raise ValueError("Supply capability versions for exactly the moves used by the catalog.")
        self._capability_versions = MappingProxyType(versions)

    def techniques(self) -> tuple[Technique, ...]:
        return tuple(entry.technique for entry in self._entries.values())

    def discover(
        self,
        query: str = "",
        *,
        applicable_to: str | None = None,
        inputs: Mapping[str, str] | None = None,
        output: str | None = None,
        effect: str | None = None,
    ) -> tuple[dict[str, object], ...]:
        """Find technique descriptions by text, category, schema types or effect."""
        terms = query.casefold().split()
        category = applicable_to.casefold() if applicable_to is not None else None
        requested_effect = effect.casefold() if effect is not None else None
        matches = []
        for technique_id in sorted(self._entries):
            technique = self._entries[technique_id].technique
            if category is not None and category not in map(
                str.casefold, technique.applicable_to
            ):
                continue
            if requested_effect is not None and requested_effect not in map(
                str.casefold, technique.effects
            ):
                continue
            searchable = " ".join(
                (
                    technique.id, technique.description, technique.canonical,
                    *technique.forms, *technique.applicable_to, *technique.preconditions,
                    *technique.effects, *technique.examples, technique.complexity or "",
                    *technique.resources, *technique.alternatives,
                )
            ).casefold()
            if any(term not in searchable for term in terms):
                continue

            definition = self._capabilities.describe(technique.move)
            properties = definition.input_schema.get("properties", {})
            if inputs and any(
                not _declares_type(properties.get(name), expected)
                for name, expected in inputs.items()
            ):
                continue
            if output is not None and not _declares_type(definition.output_schema, output):
                continue
            schemas = definition.to_dict()
            matches.append(
                {
                    **asdict(technique),
                    "input_schema": schemas["input_schema"],
                    "output_schema": schemas["output_schema"],
                }
            )
        return tuple(matches)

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
                        token.variable.name if token.variable is not None else None,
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
        """Resolve a command and check canonical replay in the same context."""
        invocation = self._resolve(sentence, context)
        if invocation.canonical == sentence:
            return invocation
        try:
            replayed = self._resolve(invocation.canonical, context)
        except CommandError:
            return replace(invocation, canonical_replayable=False)
        return replace(invocation, canonical_replayable=invocation._same_call(replayed))

    def _match_command(self, tokens: tuple[Token, ...]) -> tuple[_Registered, dict[str, Token]]:
        matches = self._matches(tokens)
        if not matches:
            raise CommandError(
                "unsupported", "The sentence does not match a registered command form."
            )
        if len(matches) > 1:
            candidates = sorted({entry.technique.id for entry, _ in matches})
            names = ", ".join(candidates)
            raise CommandError(
                "ambiguous",
                f"The sentence has multiple interpretations among {names}.",
                details={"candidates": candidates, "interpretations": len(matches)},
            )

        return matches[0]

    def _resolve(self, sentence: str, context: ReferenceContext | None) -> Invocation:
        """Resolve a single match and validate its scalar arguments."""
        entry, tokens = self._match_command(tokenize(sentence))
        arguments = {name: token.value for name, token in tokens.items()}
        canonical = arguments.copy()
        references = []
        for name, kind in sorted(entry.reference_kinds.items()):
            entity, reference = _ground_reference(name, kind, tokens[name], context)
            arguments[name] = entity.value
            canonical[name] = entity.name
            references.append(reference)

        technique = entry.technique
        schema = self._capabilities.describe(technique.move).input_schema
        try:
            validate_json_value(schema, arguments, "$arguments")
        except ValueValidationError as error:
            raise CommandError(
                "arguments",
                str(error),
                details={"technique": technique.id, "move": technique.move},
            ) from error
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

    def compile_program(
        self, source: str, *, context: ReferenceContext | None = None
    ) -> ProgramPlan:
        """Type-check all branches and preview a bounded .mt program."""
        return _compile_program(self, source, context)

    async def execute_program(
        self,
        plan: ProgramPlan,
        *,
        authorize: Callable[[Plan], bool],
        context: ReferenceContext | None = None,
    ) -> dict[str, Scalar]:
        """Authorize each reached action and return top-level named results."""
        return await _execute_program(self, plan, authorize, context)

    def contract(self, technique_id: str) -> dict[str, object]:
        """Describe the versioned contract for a registered technique as JSON data."""
        if self._contract_identity is None:
            raise CommandError("contract", "Supply an identity to construct a versioned catalog.")
        entry = self._entries.get(technique_id)
        if entry is None:
            raise CommandError("contract", f"Unknown technique {technique_id!r}.")
        technique = entry.technique
        definition = self._capabilities.describe(technique.move).to_dict()
        return {
            "catalog": asdict(self._contract_identity),
            "technique": {
                "id": technique.id,
                "version": technique.version,
                "canonical": technique.canonical,
                "forms": list(technique.forms),
                "reference_slots": [asdict(slot) for slot in technique.reference_slots],
            },
            "capability": {
                "id": technique.move,
                "version": self._capability_versions[technique.move],
                "input_schema": definition["input_schema"],
                "output_schema": definition["output_schema"],
            },
        }

    def export_vocabulary(
        self, *, technique_ids: Iterable[str] | None = None
    ) -> dict[str, object]:
        """Export selected versioned schemas and verified context-free examples."""
        if self._contract_identity is None:
            raise CommandError("contract", "Supply an identity to construct a versioned catalog.")
        if isinstance(technique_ids, str):
            raise TypeError("Supply a collection of technique IDs.")
        ids = self._entries.keys() if technique_ids is None else technique_ids
        exported = []
        for technique_id in sorted(set(ids)):
            contract = self.contract(technique_id)
            technique = self._entries[technique_id].technique
            examples = []
            if not technique.reference_slots:
                for example in technique.examples:
                    invocation = self.resolve(example)
                    if invocation.technique != technique.id or not invocation.canonical_replayable:
                        raise CommandError(
                            "vocabulary", f"An example for {technique.id!r} must replay canonically."
                        )
                    if invocation.canonical not in examples:
                        examples.append(invocation.canonical)
            exported.append(
                {
                    **contract["technique"],
                    "description": technique.description,
                    "applicable_to": list(technique.applicable_to),
                    "preconditions": list(technique.preconditions),
                    "effects": list(technique.effects),
                    "canonical_examples": examples,
                    "capability": contract["capability"],
                }
            )
        return {"format": 1, "catalog": asdict(self._contract_identity), "techniques": exported}

    def export_plan(
        self, plan: Plan, *, context: ReferenceContext | None = None
    ) -> dict[str, object]:
        """Export a verified preview and its contract as a portable record."""
        verified = self._verify_plan(plan, context)
        return {
            "format": 1,
            "contract": self.contract(verified.invocation.technique),
            "preview": verified.to_dict(),
        }

    def restore_plan(
        self, record: Mapping[str, object], *, context: ReferenceContext | None = None
    ) -> Plan:
        """Recompile a portable record against the current catalog and context."""
        if not isinstance(record, Mapping) or record.keys() != {"format", "contract", "preview"}:
            raise CommandError("portable_plan", "Expected a portable plan record.")
        if type(record["format"]) is not int or record["format"] != 1:
            raise CommandError("portable_plan", "Unsupported portable plan format.")
        preview = record["preview"]
        if not isinstance(preview, dict):
            raise CommandError("portable_plan", "Expected a preview object.")
        sentence = preview.get("sentence")
        technique_id = preview.get("technique")
        if not isinstance(sentence, str) or not isinstance(technique_id, str):
            raise CommandError("portable_plan", "Expected a sentence and technique ID.")
        if not _same_json(self.contract(technique_id), record["contract"]):
            raise CommandError("stale_contract", "The portable plan's contract has changed.")
        try:
            verified = self.compile(sentence, context=context)
        except CommandError as error:
            raise CommandError(
                "stale_preview", "The portable plan could not be recompiled.",
                details={"cause": error.to_dict()},
            ) from error
        if not _same_json(verified.to_dict(), preview):
            raise CommandError("stale_preview", "The recompiled preview differs from the record.")
        return verified

    def _verify_plan(
        self,
        plan: Plan,
        context: ReferenceContext | None,
    ) -> Plan:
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
                    "stale_context",
                    f"Resolve references again. {error}",
                    details={"cause": error.to_dict()},
                ) from error
            raise

        if verified != plan or (
            verified.invocation._argument_json() != plan.invocation._argument_json()
        ):
            if has_references:
                raise CommandError(
                    "stale_context",
                    "Reference bindings changed. Compile a new plan.",
                    details={
                        "previous": [asdict(ref) for ref in plan.invocation.references],
                        "current": [
                            asdict(ref) for ref in verified.invocation.references
                        ],
                    },
                )
            raise CommandError("plan", "The plan differs from the compiled invocation.")
        return verified

    async def execute(
        self,
        plan: Plan,
        *,
        authorize: Callable[[Plan], bool],
        context: ReferenceContext | None = None,
    ) -> object:
        """Get an explicit decision for the verified preview, then dispatch once."""
        verified = self._verify_plan(plan, context)
        if authorize(verified) is not True:
            raise CommandError(
                "denied", f"Execution denied for {verified.invocation.technique!r}."
            )

        invocation = verified.invocation
        result = self._capabilities.invoke(invocation.move, invocation.arguments)
        if inspect.isawaitable(result):
            result = await result
        return self._capabilities.serialize_result(invocation.move, result)


def _same_json(expected: object, supplied: object) -> bool:
    try:
        return json.dumps(expected, sort_keys=True, allow_nan=False) == json.dumps(
            supplied, sort_keys=True, allow_nan=False
        )
    except (TypeError, ValueError, RecursionError) as error:
        raise CommandError("portable_plan", "Expected finite JSON data.") from error


def _declares_type(schema: Mapping[str, object] | None, expected: str) -> bool:
    if not schema:
        return False
    declared = schema.get("type")
    if declared == expected or (
        isinstance(declared, (tuple, list)) and expected in declared
    ):
        return True
    return any(_declares_type(option, expected) for option in schema.get("anyOf", ()))
