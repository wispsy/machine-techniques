"""Check program contracts and lower reached actions to Function Sequence."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from functools import partial
from types import MappingProxyType
from typing import TYPE_CHECKING

from function_sequence import Ref, Script, StepFailedError
from hidden_moves.adapters import ValueValidationError, validate_json_value

from .grammar import CommandError, Scalar, Variable
from .program import Action, Conditional, parse_program
from .references import ReferenceContext, ResolvedReference, _ground_reference

if TYPE_CHECKING:
    from .catalog import Plan, TechniqueCatalog

_SCALAR_TYPES = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    type(None): "null",
}
_NUMERIC_TYPES = frozenset({"integer", "number"})


@dataclass(frozen=True, slots=True)
class _Call:
    action: Action
    technique: str
    move: str
    arguments: Mapping[str, Scalar | Variable]
    references: tuple[ResolvedReference, ...]
    effects: tuple[str, ...]
    annotations: tuple[tuple[str, bool | None], ...]
    result_types: frozenset[str] | None

    def to_dict(self) -> dict[str, object]:
        return {
            "line": self.action.line,
            "sentence": self.action.sentence,
            "technique": self.technique,
            "move": self.move,
            "arguments": {
                name: {"result": value.name} if isinstance(value, Variable) else value
                for name, value in self.arguments.items()
            },
            "references": [asdict(reference) for reference in self.references],
            "effects": list(self.effects),
            "annotations": dict(self.annotations),
            "result": self.action.result,
            "result_types": sorted(self.result_types) if self.result_types is not None else None,
        }


@dataclass(frozen=True, slots=True)
class _Branch:
    condition: Conditional
    then: tuple[_Call | _Branch, ...]
    otherwise: tuple[_Call | _Branch, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "line": self.condition.line,
            "if": {"result": self.condition.name, "equals": self.condition.value},
            "then": [item.to_dict() for item in self.then],
            "else": [item.to_dict() for item in self.otherwise],
        }


@dataclass(frozen=True, slots=True)
class ProgramPlan:
    """A catalog-bound preview of every potential action in a .mt program."""

    source: str
    _statements: tuple[_Call | _Branch, ...] = field(repr=False)
    _owner: object = field(repr=False)

    @property
    def techniques(self) -> frozenset[str]:
        """Return every technique selected anywhere in the checked program."""
        pending = list(self._statements)
        names = set()
        while pending:
            statement = pending.pop()
            if isinstance(statement, _Call):
                names.add(statement.technique)
            else:
                pending.extend(statement.then)
                pending.extend(statement.otherwise)
        return frozenset(names)

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "statements": [item.to_dict() for item in self._statements],
        }


def _schema_types(schema: Mapping[str, object] | None) -> frozenset[str] | None:
    if not schema:
        return None
    declared = schema.get("type")
    if isinstance(declared, str):
        return frozenset({declared})
    if isinstance(declared, (list, tuple)) and declared:
        return frozenset(declared)
    branches = schema.get("anyOf", ())
    if branches:
        members = [_schema_types(branch) for branch in branches]
        if all(member is not None for member in members):
            return frozenset().union(*members)
    return None


def _at_line(error: CommandError, line: int) -> CommandError:
    return CommandError(error.code, str(error), details={**error.details, "line": line})


def _check_action(
    catalog: TechniqueCatalog,
    action: Action,
    scope: dict[str, frozenset[str]],
    context: ReferenceContext | None,
) -> _Call:
    entry, tokens = catalog._match_command(action.tokens)
    technique = entry.technique
    definition = catalog._capabilities.describe(technique.move)
    properties = definition.input_schema.get("properties", {})
    arguments = {}
    references = []
    has_variables = False
    for name, token in sorted(tokens.items()):
        kind = entry.reference_kinds.get(name)
        variable = token.variable
        if variable is not None:
            if kind is not None:
                raise CommandError(
                    "program_type", f"Supply an explicit entity expression for {name!r}."
                )
            accepted = _schema_types(properties[name]) or frozenset()
            if "number" in accepted:
                accepted |= {"integer"}
            if token.possessive:
                accepted &= {"string"}
            if not scope[variable.name] <= accepted:
                raise CommandError(
                    "program_type", f"Result ${variable.name} is incompatible with argument {name!r}.",
                    details={
                        "result_types": sorted(scope[variable.name]),
                        "argument_types": sorted(accepted),
                    },
                )
            arguments[name] = variable
            has_variables = True
        elif kind is not None:
            entity, reference = _ground_reference(name, kind, token, context)
            arguments[name] = entity.value
            references.append(reference)
        else:
            arguments[name] = token.value

    try:
        if has_variables:
            for name, value in arguments.items():
                if not isinstance(value, Variable):
                    validate_json_value(properties[name], value, f"$arguments.{name}")
        else:
            validate_json_value(definition.input_schema, arguments, "$arguments")
    except ValueValidationError as error:
        raise CommandError("arguments", str(error), details={"technique": technique.id}) from error

    result_types = _schema_types(definition.output_schema)
    if action.result is not None:
        if not result_types or not result_types.issubset(_SCALAR_TYPES.values()):
            raise CommandError(
                "program_type", f"Result ${action.result} requires a declared scalar output."
            )
        scope[action.result] = result_types
    return _Call(
        action, technique.id, technique.move, MappingProxyType(arguments), tuple(references),
        technique.effects, tuple(definition.annotations.to_dict().items()), result_types,
    )


def _check_block(
    catalog: TechniqueCatalog,
    statements: tuple[Action | Conditional, ...],
    scope: dict[str, frozenset[str]],
    context: ReferenceContext | None,
) -> tuple[_Call | _Branch, ...]:
    checked: list[_Call | _Branch] = []
    for statement in statements:
        if isinstance(statement, Action):
            try:
                checked.append(_check_action(catalog, statement, scope, context))
            except CommandError as error:
                raise _at_line(error, statement.line) from error
        else:
            types = scope[statement.name]
            literal_type = _SCALAR_TYPES[type(statement.value)]
            comparable = literal_type in types or (
                literal_type in _NUMERIC_TYPES and bool(types & _NUMERIC_TYPES)
            )
            if not comparable:
                raise CommandError(
                    "program_type", f"Result ${statement.name} cannot be compared with {literal_type}.",
                    details={"line": statement.line, "result_types": sorted(types)},
                )
            checked.append(
                _Branch(
                    statement,
                    _check_block(catalog, statement.then, scope.copy(), context),
                    _check_block(catalog, statement.otherwise, scope.copy(), context),
                )
            )
    return tuple(checked)


def _compile_program(
    catalog: TechniqueCatalog, source: str, context: ReferenceContext | None
) -> ProgramPlan:
    parsed = parse_program(source)
    return ProgramPlan(source, _check_block(catalog, parsed.statements, {}, context), catalog._identity)


async def _run_action(
    catalog: TechniqueCatalog,
    call: _Call,
    authorize: Callable[[Plan], bool],
    context: ReferenceContext | None,
    values: dict[str, Scalar],
) -> object:
    sentence = call.action.sentence
    for token in reversed(call.action.tokens):
        if (variable := token.variable) is not None:
            literal = json.dumps(values[variable.name], allow_nan=False)
            sentence = sentence[:variable.start] + literal + sentence[variable.end:]
    try:
        plan = catalog.compile(sentence, context=context)
        if (plan.invocation.technique, plan.invocation.move, plan.invocation.references) != (
            call.technique, call.move, call.references,
        ):
            raise CommandError("program_plan", "The expanded action differs from its checked binding.")
        return await catalog.execute(plan, authorize=authorize, context=context)
    except CommandError as error:
        raise _at_line(error, call.action.line) from error


async def _run_branch(
    catalog: TechniqueCatalog,
    branch: _Branch,
    authorize: Callable[[Plan], bool],
    context: ReferenceContext | None,
    values: dict[str, Scalar],
) -> None:
    left = values[branch.condition.name]
    right = branch.condition.value
    compatible = type(left) is type(right) or (
        type(left) in (int, float) and type(right) in (int, float)
    )
    selected = branch.then if compatible and left == right else branch.otherwise
    if selected:
        await _run_block(catalog, selected, authorize, context, values)


async def _run_block(
    catalog: TechniqueCatalog,
    statements: tuple[_Call | _Branch, ...],
    authorize: Callable[[Plan], bool],
    context: ReferenceContext | None,
    inherited: dict[str, Scalar],
) -> dict[str, Scalar]:
    script = Script("machine-techniques.program")
    values: dict[str, Scalar | Ref] = dict(inherited)
    exports = {}
    for statement in statements:
        if isinstance(statement, _Call):
            arguments = {
                value.name: values[value.name]
                for value in statement.arguments.values()
                if isinstance(value, Variable)
            }
            result = script.add_function(
                partial(_run_action, catalog, statement, authorize, context),
                arguments, step_id=f"line-{statement.action.line}",
            )
            if statement.action.result is not None:
                name = statement.action.result
                values[name] = result
                exports[name] = result.step_id
        else:
            script.add_function(
                partial(_run_branch, catalog, statement, authorize, context),
                values, step_id=f"line-{statement.condition.line}",
            )
    try:
        progress = await script.arun()
    except StepFailedError as error:
        cause = error.__cause__
        if isinstance(cause, CommandError):
            raise cause from None
        line = int(error.step_id.removeprefix("line-"))
        raise CommandError("program_execution", str(cause), details={"line": line}) from error
    return {name: progress.results[step] for name, step in exports.items()}


async def _execute_program(
    catalog: TechniqueCatalog,
    plan: ProgramPlan,
    authorize: Callable[[Plan], bool],
    context: ReferenceContext | None,
) -> dict[str, Scalar]:
    if not isinstance(plan, ProgramPlan) or plan._owner is not catalog._identity:
        raise CommandError(
            "program_plan", "Compile the program with this technique catalog before executing it."
        )
    verified = _compile_program(catalog, plan.source, context)
    previous = json.dumps(plan.to_dict(), sort_keys=True)
    current = json.dumps(verified.to_dict(), sort_keys=True)
    if previous != current:
        raise CommandError(
            "program_plan", "The checked program bindings changed. Compile a fresh program."
        )
    return await _run_block(catalog, verified._statements, authorize, context, {})
