"""Typed entities and explicit reference resolution for an action context."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from .grammar import CommandError, Scalar, Token

ReferenceSource = Literal["name", "alias", "pronoun"]


def _ground_reference(
    name: str, kind: str, token: Token, context: ReferenceContext | None
) -> tuple[Entity, ResolvedReference]:
    if context is None:
        raise CommandError(
            "reference_context",
            f"Supply a reference context for {name!r}.",
            details={"argument": name, "kind": kind},
        )
    return context._resolve(name, kind, token)


@dataclass(frozen=True, slots=True)
class ReferenceSlot:
    """An argument whose spoken value names an entity of the given kind."""

    argument: str
    kind: str


@dataclass(frozen=True, slots=True)
class Entity:
    """An application-owned identity and the scalar passed to its capability."""

    id: str
    kind: str
    name: str
    value: Scalar
    aliases: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.aliases, str):
            raise TypeError("Supply aliases as a collection of names.")
        aliases = tuple(self.aliases)
        for text in (self.id, self.kind, self.name, *aliases):
            if (
                not isinstance(text, str)
                or not text
                or text != text.strip()
                or not text.isprintable()
            ):
                raise ValueError(
                    "Entity identities, kinds, and names require nonempty printable text."
                )
        if type(self.value) not in (str, int, float, bool, type(None)) or (
            isinstance(self.value, float) and not math.isfinite(self.value)
        ):
            raise ValueError(
                "An entity's capability value must be a finite JSON scalar."
            )
        object.__setattr__(self, "aliases", aliases)


@dataclass(frozen=True, slots=True)
class ResolvedReference:
    """Evidence carried from resolution into the host's execution preview."""

    argument: str
    expression: str
    via: ReferenceSource
    entity_id: str
    kind: str
    name: str


@dataclass(frozen=True, slots=True)
class ReferenceContext:
    """An explicit snapshot of available entities and the host's current focus."""

    entities: tuple[Entity, ...]
    focus: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.focus, str):
            raise TypeError("Supply focus as a collection of entity IDs.")
        entities = tuple(self.entities)
        focus = tuple(self.focus)
        ids = {entity.id for entity in entities}
        if len(ids) != len(entities):
            raise ValueError("Entity IDs must be unique within a reference context.")
        if not ids.issuperset(focus):
            raise ValueError("Focus must identify entities in the reference context.")
        object.__setattr__(self, "entities", entities)
        object.__setattr__(self, "focus", focus)

    def _resolve(
        self, argument: str, kind: str, token: Token
    ) -> tuple[Entity, ResolvedReference]:
        details: dict[str, object] = {
            "argument": argument,
            "kind": kind,
            "expression": token.value,
        }
        if not isinstance(token.value, str):
            raise CommandError(
                "reference_missing",
                f"Supply a {kind} name for {argument!r}.",
                details=details,
            )
        expression = token.value
        key = expression.casefold()
        matches: list[tuple[Entity, ReferenceSource]] = []
        focused = frozenset(self.focus)
        for entity in self.entities:
            if entity.kind != kind:
                continue
            if token.is_pronoun:
                if entity.id in focused:
                    matches.append((entity, "pronoun"))
            elif entity.name.casefold() == key:
                matches.append((entity, "name"))
            elif any(alias.casefold() == key for alias in entity.aliases):
                matches.append((entity, "alias"))

        if not matches:
            raise CommandError(
                "reference_missing",
                f"No {kind} matches {expression!r}. Supply an explicit name.",
                details=details,
            )
        if len(matches) > 1:
            candidates = [
                {"entity_id": entity.id, "name": entity.name}
                for entity, _ in sorted(matches, key=lambda match: match[0].id)
            ]
            details["candidates"] = candidates
            identities = ", ".join(candidate["entity_id"] for candidate in candidates)
            raise CommandError(
                "reference_ambiguous",
                f"{expression!r} matches several {kind} entities ({identities}). Supply a unique name.",
                details=details,
            )
        entity, via = matches[0]
        return entity, ResolvedReference(
            argument, expression, via, entity.id, entity.kind, entity.name
        )
