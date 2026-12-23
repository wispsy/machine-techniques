"""Preview explicit Thoughtform-shaped proposals within a host's selection."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from .catalog import Plan, ProgramPlan, TechniqueCatalog
from .grammar import MAX_COMMAND_LENGTH, CommandError
from .references import ReferenceContext

COMMAND_ACTION = "technique.command"
PROGRAM_ACTION = "technique.program"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_FIELDS = frozenset({"actor_id", "kind", "target", "value"})


def _identifier(value: object) -> bool:
    return isinstance(value, str) and _IDENTIFIER.fullmatch(value) is not None


@dataclass(frozen=True, slots=True)
class _Proposal:
    actor_id: str
    kind: str
    target: str | None
    value: str


def _parse_action(record: Mapping[str, object]) -> _Proposal:
    if not isinstance(record, Mapping) or record.keys() != _FIELDS:
        raise CommandError("action", "Supply one explicit action with actor_id, kind, target and value.")
    actor, kind, target, value = (record[name] for name in ("actor_id", "kind", "target", "value"))
    if not _identifier(actor) or kind not in (COMMAND_ACTION, PROGRAM_ACTION):
        raise CommandError("action", "Supply a valid actor ID and a supported action kind.")
    if (kind == COMMAND_ACTION and not _identifier(target)) or (
        kind == PROGRAM_ACTION and target is not None
    ):
        raise CommandError("action", "Command targets require a technique ID and program targets require null.")
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_COMMAND_LENGTH:
        raise CommandError("action", f"Action text must contain 1–{MAX_COMMAND_LENGTH} characters.")
    return _Proposal(actor, kind, target, value)


def _compile_action(
    catalog: TechniqueCatalog, proposal: _Proposal, context: ReferenceContext | None
) -> Plan | ProgramPlan:
    if proposal.kind == PROGRAM_ACTION:
        return catalog.compile_program(proposal.value, context=context)
    plan = catalog.compile(proposal.value, context=context)
    if plan.invocation.technique != proposal.target:
        raise CommandError(
            "action_target", "The command resolves to a different technique than the target.",
            details={"target": proposal.target, "resolved": plan.invocation.technique},
        )
    return plan


@dataclass(frozen=True, slots=True)
class ActionInterface:
    """A passive action boundary for one host-selected actor and vocabulary."""

    catalog: TechniqueCatalog
    actor_id: str
    allowed: tuple[str, ...] = ()
    allow_programs: bool = False

    def __post_init__(self) -> None:
        if not _identifier(self.actor_id) or type(self.allow_programs) is not bool:
            raise ValueError("Supply a valid actor ID and an explicit boolean program setting.")
        selected = {technique.id for technique in self.catalog.techniques()}
        if (
            not isinstance(self.allowed, tuple)
            or not all(_identifier(name) and name in selected for name in self.allowed)
            or len(set(self.allowed)) != len(self.allowed)
        ):
            raise ValueError("Select a tuple of distinct technique IDs from the catalog.")

    def vocabulary(self) -> dict[str, object]:
        """Describe only the techniques selected for this consumer."""
        return self.catalog.export_vocabulary(technique_ids=self.allowed)

    def action_schema(self) -> dict[str, object]:
        """Describe the Thoughtform-shaped proposal envelope as JSON Schema."""
        schema = {"$schema": "https://json-schema.org/draft/2020-12/schema"}
        if not self.allowed:
            return {**schema, "not": {}}
        variants = [(COMMAND_ACTION, {"enum": sorted(self.allowed)})]
        if self.allow_programs:
            variants.append((PROGRAM_ACTION, {"type": "null"}))
        return {
            **schema,
            "type": "object",
            "required": sorted(_FIELDS),
            "additionalProperties": False,
            "properties": {
                "actor_id": {"const": self.actor_id},
                "kind": {},
                "target": {},
                "value": {"type": "string", "minLength": 1, "maxLength": MAX_COMMAND_LENGTH},
            },
            "oneOf": [
                {"properties": {"kind": {"const": kind}, "target": target}}
                for kind, target in variants
            ],
        }

    def preview(
        self, record: Mapping[str, object], *, context: ReferenceContext | None = None
    ) -> Plan | ProgramPlan:
        """Check scope and compile exactly one structured proposal without dispatch."""
        proposal = _parse_action(record)
        if proposal.actor_id != self.actor_id:
            raise CommandError("action_policy", "The action belongs to a different actor.")
        if proposal.kind == PROGRAM_ACTION:
            if not self.allow_programs:
                raise CommandError("action_policy", "Program proposals are disabled for this actor.")
        elif proposal.target not in self.allowed:
            raise CommandError("action_policy", "The target technique is outside this actor's selection.")
        plan = _compile_action(self.catalog, proposal, context)
        if isinstance(plan, ProgramPlan) and not plan.techniques.issubset(self.allowed):
            raise CommandError("action_policy", "The program uses techniques outside this actor's selection.")
        return plan
